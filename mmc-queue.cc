
// ns-3.41. Run mmc-queue from scratch through the ns-3 runner.
// A UDP source feeds one shared application FIFO served by c parallel workers.
//
// One execution = one independent replication of one configuration:
//   client node --(UDP over a point-to-point link)--> server node
//   RequestSource sends warmup + measured requests (Poisson or evenly spaced),
//   QueueServer queues them in one FIFO and serves them with c workers (exponential or fixed service).
// At the end, main() prints a CSV header and exactly one data row for Python.
#include "ns3/core-module.h"
#include "ns3/internet-module.h"
#include "ns3/network-module.h"
#include "ns3/netanim-module.h"
#include "ns3/point-to-point-module.h"

#include <algorithm>
#include <cmath>
#include <deque>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <memory>
#include <string>

using namespace ns3;

static int requestBytes = 64;        // payload of one request packet
static constexpr uint16_t SERVER_PORT = 9000;   // UDP port of the queue server

// Client application: generates the arrival process.
// "poisson" draws exponential gaps (M), "constant" uses a fixed gap 1/lambda (D).
class RequestSource : public Application
{
  public:
    // Use the same mean interarrival time for both source models.
    //   destination: server address and port; lambda: arrivals per second;
    //   total: warmup + measured requests to send; arrivalModel: "poisson" or "constant".
    void Setup(Address destination, double lambda, uint32_t total, const std::string& arrivalModel)
    {
        m_destination = destination;
        m_total = total;
        m_arrivalModel = arrivalModel;
        m_fixedInterval = Seconds(1.0 / lambda);
        m_interarrival = CreateObject<ExponentialRandomVariable>();
        m_interarrival->SetAttribute("Mean", DoubleValue(1.0 / lambda));
        m_interarrival->SetStream(0); // A separate stream is used for service times.
    }

    // Return the number of requests actually sent over UDP.
    uint32_t GetSentCount() const
    {
        return m_sent;
    }

  private:
    // Connect the UDP socket and schedule the first request.
    void StartApplication() override
    {
        m_socket = Socket::CreateSocket(GetNode(), UdpSocketFactory::GetTypeId());
        NS_ABORT_MSG_IF(m_socket->Bind() < 0 || m_socket->Connect(m_destination) < 0,
                        "Cannot connect source UDP socket");
        Simulator::Schedule(NextInterval(), &RequestSource::Send, this);
    }

    // M uses exponential intervals. D uses the fixed mean interval.
    Time NextInterval()
    {
        return m_arrivalModel == "constant" ? m_fixedInterval : Seconds(m_interarrival->GetValue());
    }

    // Timestamp each request so the server can measure link delay separately.
    void Send()
    {
        Ptr<Packet> packet = Create<Packet>(requestBytes);
        TimestampTag timestamp;
        timestamp.SetTimestamp(Simulator::Now());
        packet->AddPacketTag(timestamp);
        NS_ABORT_MSG_IF(m_socket->Send(packet) != requestBytes, "UDP send failed");
        ++m_sent;
        if (m_sent < m_total) // stop after exactly warmup + measured requests
        {
            Simulator::Schedule(NextInterval(), &RequestSource::Send, this);
        }
    }

    Ptr<Socket> m_socket;
    Ptr<ExponentialRandomVariable> m_interarrival; // gaps for the Poisson source
    Address m_destination;
    uint32_t m_total = 0;  // requests to send
    uint32_t m_sent = 0;   // requests sent so far
    std::string m_arrivalModel;
    Time m_fixedInterval;  // 1/lambda for the constant source
};

// Server application: one shared FIFO in front of c identical workers.
// It measures the requests that arrive after the warmup (the measured cohort):
//   - per request: waiting time, response time and service time;
//   - over time: queue length and busy workers, integrated as in (3.1)-(3.3)
//     between the last warmup arrival and the last measured arrival.
class QueueServer : public Application
{
  public:
    // Attach optional NetAnim counters to observe the application queue.
    void SetAnimation(AnimationInterface* animation)
    {
        m_animation = animation;
        m_queueCounter = animation->AddNodeCounter("Application FIFO length", AnimationInterface::UINT32_COUNTER);
        m_busyCounter = animation->AddNodeCounter("Busy workers", AnimationInterface::UINT32_COUNTER);
        m_doneCounter = animation->AddNodeCounter("Completed requests", AnimationInterface::UINT32_COUNTER);
        RecordState();
    }

    // Configure c workers, their service times and optional CSV tracing.
    //   workers: c; mu: service rate per worker per second;
    //   warmup / measured: request counts; traceFile / queueTrace: optional CSV paths ("" = off).
    void Setup(uint32_t workers, double mu, const std::string& serviceModel,
               uint32_t warmup, uint32_t measured,
               const std::string& traceFile, const std::string& queueTrace)
    {
        m_workers = workers;
        m_warmup = warmup;
        m_measured = measured;
        m_started = warmup == 0; // with no warmup, measurement starts at time 0
        m_serviceModel = serviceModel;
        if (serviceModel == "deterministic")
        {
            // M/D/c: every request occupies one worker for exactly 1/mu seconds.
            m_service = CreateObject<ConstantRandomVariable>();
            m_service->SetAttribute("Constant", DoubleValue(1.0 / mu));
        }
        else
        {
            m_service = CreateObject<ExponentialRandomVariable>();
            m_service->SetAttribute("Mean", DoubleValue(1.0 / mu));
        }
        m_service->SetStream(1); // Keep service samples independent of the source.
        if (!traceFile.empty())
        {
            m_trace.open(traceFile);
            NS_ABORT_MSG_IF(!m_trace, "Cannot write trace file");
            m_trace << "id,measured,arrival_s,start_s,completion_s\n" << std::setprecision(17);
        }
        if (!queueTrace.empty())
        {
            m_queueTrace.open(queueTrace);
            NS_ABORT_MSG_IF(!m_queueTrace, "Cannot write queue trace");
            m_queueTrace << "time_s,queue_length,busy_workers\n0,0,0\n" << std::setprecision(17);
        }
    }

    // Check all request counts and emit the single CSV row read by Python.
    //   sent: packets sent by the client; model: arrival model name for the output.
    void PrintResult(uint32_t sent, const std::string& model) const
    {
        // Conservation over the window, equation (3.4): A - D = N_end - N_start.
        const double duration = m_end - m_start;
        const int64_t flowResidual = int64_t(m_measured) - m_windowDepartures - (m_nEnd - m_nStart);
        NS_ABORT_MSG_IF(m_received != sent || sent != m_warmup + m_measured,
                        "Network lost requests: sent=" << sent << " received=" << m_received);
        NS_ABORT_MSG_IF(!m_finished || m_completed != m_measured || m_busy || !m_queue.empty()
                        || flowResidual != 0 || duration <= 0, "Invalid cohort or conservation");

        // Time averages over the window W and per-request averages over the cohort.
        const double averageQueue = m_areaQueue / duration;
        const double averageBusy = m_areaBusy / duration;
        const double averageResponse = m_sumResponse / m_measured;
        const double throughput = m_windowDepartures / duration;
        const double throughputMbps = throughput * requestBytes * 8.0 / 1e6;
        // Little's law check N = lambda T; reported, not enforced.
        const double littleResidual = averageQueue + averageBusy - throughput * averageResponse;

        // Column order must match what lab/experiment.py simulate_once expects.
        std::cout << "engine,ns3_version,arrival_model,service_model,wait_prob,avg_queue,avg_wait_s,avg_response_s,"
            "avg_system,utilization,throughput_rps,throughput_mbps,avg_service_s,arrivals,generated_arrivals,"
            "network_sent,network_received,max_network_delay_s,waited_arrivals,cohort_completed,"
            "departures_in_window,number_at_start,number_at_end,warmup_s,measurement_s,flow_residual,little_residual\n";
        std::cout << std::setprecision(17) << "ns-3,3.41," << model << ',' << m_serviceModel << ','
            << double(m_waited) / m_measured << ',' << averageQueue << ',' << m_sumWait / m_measured << ','
            << averageResponse << ',' << averageQueue + averageBusy << ',' << averageBusy / m_workers << ','
            << throughput << ',' << throughputMbps << ','
            << m_sumService / m_measured << ',' << m_measured << ',' << m_received << ',' << sent << ','
            << m_received << ',' << m_maxNetworkDelay << ',' << m_waited << ',' << m_completed << ','
            << m_windowDepartures << ',' << m_nStart << ',' << m_nEnd << ',' << m_start << ','
            << duration << ',' << flowResidual << ',' << littleResidual << '\n';
    }

  private:
    // One request inside the server.
    struct Job
    {
        uint32_t id;     // 1-based arrival order at the server
        Time arrival;    // time the packet reached the server
        Time start;      // time a worker started serving it
        Time service;    // sampled service time
        bool measured;   // true after the warmup (part of the measured cohort)
    };

    // Accept requests on the server port and install the socket callback.
    void StartApplication() override
    {
        m_socket = Socket::CreateSocket(GetNode(), UdpSocketFactory::GetTypeId());
        NS_ABORT_MSG_IF(m_socket->Bind(InetSocketAddress(Ipv4Address::GetAny(), SERVER_PORT)) < 0,
                        "Cannot bind server UDP socket");
        m_socket->SetRecvCallback(MakeCallback(&QueueServer::Receive, this));
    }

    // Integrate the previous queue length and busy count up to this event.
    // The state is constant between events, so each step adds value * elapsed time.
    void Integrate()
    {
        const double now = Simulator::Now().GetSeconds();
        if (m_started && !m_finished)
        {
            m_areaQueue += m_queue.size() * (now - m_last);
            m_areaBusy += m_busy * (now - m_last);
        }
        m_last = now;
    }

    // Assign each arrival to an idle worker or to the back of the shared FIFO.
    void Receive(Ptr<Socket> socket)
    {
        Ptr<Packet> packet;
        while ((packet = socket->Recv()))
        {
            TimestampTag timestamp;
            NS_ABORT_MSG_IF(!packet->PeekPacketTag(timestamp), "Missing source timestamp");
            m_maxNetworkDelay = std::max(m_maxNetworkDelay,
                (Simulator::Now() - timestamp.GetTimestamp()).GetSeconds());
            Integrate(); // close the interval that ends at this arrival
            ++m_received;
            NS_ABORT_MSG_IF(m_received > m_warmup + m_measured, "Too many requests");
            const bool measured = m_received > m_warmup;
            Job job{m_received, Simulator::Now(), Time(), Seconds(m_service->GetValue()), measured};
            // A free worker serves the request at once; otherwise it waits at the back.
            if (m_busy < m_workers)
            {
                StartJob(job);
            }
            else
            {
                m_queue.push_back(job);
                if (measured)
                {
                    ++m_waited;
                }
            }
            UpdateMeasurementWindow();
            RecordState();
        }
    }

    // Sample occupancy after admitting the last warmup or measured arrival.
    void UpdateMeasurementWindow()
    {
        const double now = Simulator::Now().GetSeconds();
        if (!m_started && m_received == m_warmup) // last warmup arrival: window opens
        {
            m_started = true;
            m_start = now;
            m_nStart = m_busy + m_queue.size();
        }
        if (m_received == m_warmup + m_measured)
        {
            // The time averages stop here, but service events continue until the queue drains.
            m_finished = true;
            m_end = now;
            m_nEnd = m_busy + m_queue.size();
        }
    }

    // Occupy one worker and schedule its completion at the sampled service time.
    void StartJob(Job job)
    {
        ++m_busy;
        job.start = Simulator::Now();
        Simulator::Schedule(job.service, &QueueServer::Complete, this, job);
    }

    // Record the completed job and give the freed worker the oldest waiting job.
    void Complete(Job job)
    {
        Integrate(); // close the interval that ends at this completion
        --m_busy;
        if (m_started && !m_finished)
        {
            ++m_windowDepartures;
        }
        if (job.measured)
        {
            ++m_completed;
            m_sumWait += (job.start - job.arrival).GetSeconds();
            m_sumResponse += (Simulator::Now() - job.arrival).GetSeconds();
            m_sumService += (Simulator::Now() - job.start).GetSeconds();
        }
        if (m_trace.is_open())
        {
            m_trace << job.id << ',' << job.measured << ',' << job.arrival.GetSeconds() << ','
                    << job.start.GetSeconds() << ',' << Simulator::Now().GetSeconds() << '\n';
        }
        // FIFO: the freed worker takes the request at the head of the queue.
        if (!m_queue.empty())
        {
            Job next = m_queue.front();
            m_queue.pop_front();
            StartJob(next);
        }
        RecordState();
    }

    // Record the current state after an arrival or completion for replay.
    void RecordState()
    {
        if (m_queueTrace.is_open())
        {
            m_queueTrace << Simulator::Now().GetSeconds() << ',' << m_queue.size() << ',' << m_busy << '\n';
        }
        if (!m_animation)
        {
            return;
        }
        // NetAnim: counters, label, and red when all workers are busy.
        const uint32_t node = GetNode()->GetId();
        m_animation->UpdateNodeCounter(m_queueCounter, node, m_queue.size());
        m_animation->UpdateNodeCounter(m_busyCounter, node, m_busy);
        m_animation->UpdateNodeCounter(m_doneCounter, node, m_received - m_queue.size() - m_busy);
        m_animation->UpdateNodeDescription(node, "FIFO=" + std::to_string(m_queue.size())
            + " | Busy=" + std::to_string(m_busy) + "/" + std::to_string(m_workers));
        m_animation->UpdateNodeColor(node, m_busy == m_workers ? 220 : 37,
                                    m_busy == m_workers ? 80 : 99, 80);
    }

    // Optional visual and trace output.
    AnimationInterface* m_animation = nullptr;
    uint32_t m_queueCounter = 0, m_busyCounter = 0, m_doneCounter = 0;
    std::ofstream m_trace;
    std::ofstream m_queueTrace;

    // Application state and request counts.
    Ptr<Socket> m_socket;
    std::string m_serviceModel;
    Ptr<RandomVariableStream> m_service;
    std::deque<Job> m_queue;
    uint32_t m_workers = 0, m_warmup = 0, m_measured = 0, m_busy = 0;
    uint32_t m_received = 0, m_waited = 0, m_completed = 0, m_windowDepartures = 0;

    // Boundary counts and time integrals for the measurement window.
    int64_t m_nStart = 0, m_nEnd = 0;
    bool m_started = false, m_finished = false;
    double m_start = 0, m_end = 0, m_last = 0;
    double m_maxNetworkDelay = 0;
    // Areas under the queue-length and busy-worker curves, and per-request sums.
    double m_areaQueue = 0, m_areaBusy = 0, m_sumWait = 0, m_sumResponse = 0, m_sumService = 0;
};

// Parse one run, build the two-node topology, and let ns-3 drain all requests.
int main(int argc, char* argv[])
{
    // These defaults reproduce Exercise 3.3 when running the C++ target directly.
    uint32_t servers = 4;
    uint32_t warmup = 5000;
    uint32_t arrivals = 100000;
    uint32_t baseSeed = 2026;
    uint64_t run = 1;
    double lambda = 2.0;        // Requests per second.
    double mu = 40.0 / 60.0;   // Requests per second per worker.
    std::string linkRate = "1Gbps";
    std::string linkDelay = "1us";
    std::string serviceModel = "exponential";
    std::string arrivalModel = "poisson", traceFile, queueTrace, pcapPrefix, animationFile;

    // Python passes every value below; see simulate_once in lab/experiment.py.
    CommandLine cmd(__FILE__);
    cmd.AddValue("servers", "Parallel worker slots in one server node", servers);
    cmd.AddValue("lambda", "Total arrival rate per second", lambda);
    cmd.AddValue("mu", "Service rate per worker per second", mu);
    cmd.AddValue("warmup", "Exact warmup arrivals", warmup);
    cmd.AddValue("arrivals", "Exact measured arrivals", arrivals);
    cmd.AddValue("baseSeed", "ns-3 RNG base seed", baseSeed);
    cmd.AddValue("run", "Independent ns-3 RNG run/substream number", run);
    cmd.AddValue("arrivalModel", "poisson or constant", arrivalModel);
    cmd.AddValue("serviceModel", "exponential or deterministic", serviceModel);
    cmd.AddValue("requestBytes", "UDP payload in bytes", requestBytes);
    cmd.AddValue("linkRate", "Point-to-point data rate (e.g. 1Gbps)", linkRate);
    cmd.AddValue("linkDelay", "Point-to-point propagation delay (e.g. 1us)", linkDelay);
    cmd.AddValue("traceFile", "Optional per-request CSV for a small demonstration", traceFile);
    cmd.AddValue("queueTrace", "Optional time_s,queue_length,busy_workers CSV", queueTrace);
    cmd.AddValue("pcapPrefix", "Optional prefix for link packet captures", pcapPrefix);
    cmd.AddValue("animationFile", "Optional XML trace to open in NetAnim", animationFile);
    cmd.Parse(argc, argv);
    // Reject unstable (lambda >= c mu) or out-of-range parameters before simulating.
    NS_ABORT_MSG_IF(arrivalModel != "poisson" && arrivalModel != "constant", "Use poisson or constant");
    NS_ABORT_MSG_IF(serviceModel != "exponential" && serviceModel != "deterministic",
                    "Use exponential or deterministic service");
    NS_ABORT_MSG_IF(serviceModel == "deterministic" && arrivalModel != "poisson", "Choose M/M/c, D/M/c or M/D/c");
    NS_ABORT_MSG_IF(requestBytes < 1 || requestBytes > 65507, "Invalid UDP payload size");
    NS_ABORT_MSG_IF(!servers || !arrivals || !std::isfinite(lambda) || !std::isfinite(mu)
                    || lambda <= 0 || mu <= 0 || lambda >= servers * mu || !baseSeed || baseSeed >= 4294944443u
                    || uint64_t(warmup) + arrivals >= (uint64_t(1) << 32)
                    || !run || run >= (uint64_t(1) << 51), "Invalid stable queue parameters");
    // Same base seed for all runs; the run number selects an independent substream.
    RngSeedManager::SetSeed(baseSeed);
    RngSeedManager::SetRun(run);

    // Install the point-to-point link and assign the IPv4 subnet.
    NodeContainer nodes;
    nodes.Create(2); // client and one multicore application server
    PointToPointHelper link;
    link.SetDeviceAttribute("DataRate", StringValue(linkRate));
    link.SetChannelAttribute("Delay", StringValue(linkDelay));
    NetDeviceContainer devices = link.Install(nodes);
    InternetStackHelper internet;
    internet.SetIpv6StackInstall(false);
    internet.Install(nodes);
    Ipv4AddressHelper addresses;
    addresses.SetBase("10.1.1.0", "255.255.255.0");
    Ipv4InterfaceContainer interfaces = addresses.Assign(devices);

    // Start the receiver first so it is ready before the sender can queue its first request.
    Ptr<QueueServer> server = CreateObject<QueueServer>();
    server->Setup(servers, mu, serviceModel, warmup, arrivals, traceFile, queueTrace);
    nodes.Get(1)->AddApplication(server);
    server->SetStartTime(Seconds(0));
    Ptr<RequestSource> source = CreateObject<RequestSource>();
    source->Setup(InetSocketAddress(interfaces.GetAddress(1), SERVER_PORT),
                  lambda, warmup + arrivals, arrivalModel);
    nodes.Get(0)->AddApplication(source);
    source->SetStartTime(Seconds(0));
    if (!pcapPrefix.empty())
    {
        link.EnablePcapAll(pcapPrefix);
    }

    // Optional NetAnim replay (used only by the short demo runs).
    std::unique_ptr<AnimationInterface> animation;
    if (!animationFile.empty())
    {
        AnimationInterface::SetConstantPosition(nodes.Get(0), 10, 20);
        AnimationInterface::SetConstantPosition(nodes.Get(1), 70, 40);
        animation = std::make_unique<AnimationInterface>(animationFile);
        animation->SetMobilityPollInterval(Seconds(10));
        animation->UpdateNodeDescription(0, "Client | " + arrivalModel + " UDP");
        animation->UpdateNodeColor(0, 37, 99, 235);
        animation->UpdateNodeSize(0, 3, 3);
        animation->UpdateNodeSize(1, 3, 3);
        server->SetAnimation(animation.get());
    }

    // Run until no events remain: all requests are sent, served and the queue is empty.
    Simulator::Run();
    server->PrintResult(source->GetSentCount(), arrivalModel);
    Simulator::Destroy();
    return 0;
}
