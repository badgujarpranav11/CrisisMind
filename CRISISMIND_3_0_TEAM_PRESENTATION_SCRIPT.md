# CrisisMind 3.0: Team Presentation Script

**Project Title:** CrisisMind 3.0: AI-Assisted Multi-Disaster Emergency Decision-Support Platform  
**Target Evaluation:** Avishkar Research Convention / Academic Capstone Defense  
**Total Allocated Time:** 15–20 Minutes (10 min Presentation + 5 min Live Demo + 5 min Viva)  
**Team Members:**
- **Speaker 1:** Pranav Badgujar (*Architecture & Security Lead*)
- **Speaker 2:** Swarangi Parab (*Frontend & Multilingual Ingestion Lead*)
- **Speaker 3:** Sanskruti Shinde (*AI Triage & Simulation Lead*)
- **Speaker 4:** Vaishnavi Thamke (*QA, Testing & Verification Lead*)

---

## Part 1: Introduction, Problem Statement & System Architecture
**Speaker:** Pranav Badgujar  
**Duration:** ~3.0 Minutes (Slides 1–3)

### [Slide 1: Title & Team Introduction]
*"Good morning, respected judges, faculty members, and fellow researchers. I am Pranav Badgujar, and along with my colleagues Swarangi Parab, Sanskruti Shinde, and Vaishnavi Thamke, we are proud to present **CrisisMind 3.0: An AI-Assisted Multi-Disaster Emergency Decision-Support Platform**.*

*Our project addresses one of the most critical challenges of our modern urban era: the breakdown of communication and tactical decision-making during sudden catastrophic disasters such as urban floods, industrial fires, earthquakes, and cyclones.*

### [Slide 2: The Problem: Information Breakdown in Urban Crises]
*When a disaster occurs, every second directly impacts human survival. However, in our analysis of urban disaster management in developing regions, we found that emergency response centers face four massive structural bottlenecks:*

*First, **linguistic and acoustic friction**: citizens calling in distress speak regional vernaculars like Hindi and Marathi under severe background noise. Human operators struggle to rapidly transcribe and structure these reports.*

*Second, **cognitive overload**: emergency lines receive thousands of redundant, unstructured messages across phone calls, WhatsApp, and social media without automated, objective triage.*

*Third, **black-box AI skepticism**: while deep learning models exist, dispatchers routinely reject opaque probability scores that cannot explain why one incident takes priority over another.*

*And fourth, **infrastructure vulnerability**: disasters frequently destroy power grids and cellular towers. If an emergency reporting application is purely cloud-dependent, it fails the exact moment it is needed most.*

### [Slide 3: Proposed Solution: CrisisMind 3.0 Ecosystem]
*CrisisMind 3.0 was engineered specifically to solve these four vulnerabilities.*

*We have designed a complete, resilient decision-support ecosystem. It begins with zero-friction, multilingual citizen reporting via web and voice in English, Hindi, and Marathi. It processes this data through an explainable, dual-mode AI triage engine that calculates a deterministic Crisis Priority Score bounded between 0 and 100.*

*This feeds directly into an interactive, real-time Command & Control center, supported by an agent-based Digital Twin simulation engine for casualty forecasting. Underneath, our system is hardened with seven enterprise-grade security controls and client-side offline synchronization.*

*To walk you through how citizens interact with CrisisMind 3.0 and how we ingest vernacular voice data, I now invite Swarangi Parab."*

---

## Part 2: Citizen Portal & Multilingual Voice Ingestion
**Speaker:** Swarangi Parab  
**Duration:** ~2.5 Minutes (Slide 4)

### [Slide 4: Multilingual Voice Reporting & Human-in-the-Loop Triage]
*"Thank you, Pranav. Respected evaluators, accessibility during a crisis cannot be an afterthought. If a citizen is trapped in a flooded building or escaping a fire, they do not have the time to fill out complex forms or create an account.*

*In CrisisMind 3.0, the Citizen Reporting Portal requires zero login or registration. A citizen can immediately choose between structured text entry or one-touch voice recording. Our voice module—**CrisisMind Voice**—directly accepts audio input in Hindi, Marathi, or English.*

*When an audio clip is recorded, the browser transmits the audio to our backend service, which leverages Google Gemini and our local NLP pipeline to transcribe the speech and extract four vital pieces of information:*
1. *The disaster type,*
2. *The specific landmark or location,*
3. *The number of casualties, and*
4. *The immediate urgency level.*

*Now, a critical ethical and operational principle in our engineering is **Mandatory Human-in-the-Loop Confirmation**. We never allow raw AI transcriptions to automatically trigger emergency dispatches. Instead, the extracted entities are immediately presented to the citizen in an editable review screen. The citizen can verify or correct the casualty count and address with a single tap before final submission.*

*Once submitted, the citizen receives a cryptographically secure, random tracking token. This allows them to monitor the live status of their rescue effort without storing or exposing any personally identifiable information.*

*Now, once that verified incident enters our backend, how does the system evaluate its urgency and prioritize it against hundreds of other calls? To explain our AI triage and Crisis Priority Score methodology, I hand over to Sanskruti Shinde."*

---

## Part 3: AI Triage, Crisis Priority Score & Digital Twin Simulation
**Speaker:** Sanskruti Shinde  
**Duration:** ~3.0 Minutes (Slides 5–7)

### [Slide 5: Explainable AI: Crisis Priority Score (CPS)]
*"Thank you, Swarangi. At the heart of CrisisMind 3.0 is a fundamental commitment to **Explainable Artificial Intelligence**.*

*In emergency dispatch, an incident commander cannot trust a black-box percentage. They need to know exactly which factors drive an incident's priority. We developed the **Crisis Priority Score (CPS)**, an explainable mathematical formulation bounded strictly between 0 and 100.*

*The formula evaluates five observable dimensions:*
- *First, a **Base Severity Score ($B_{\text{type}}$)**: structural fires and collapsed buildings start at 40 points, flash floods at 35, and cyclones at 30.*
- *Second, a **Casualty Multiplier**: we assign 8 points per reported victim, capped at 40 points.*
- *Third, a **Vulnerability Bonus**: if infants, pregnant women, or elderly citizens are trapped, 15 points are added.*
- *Fourth, **Secondary Hazard Modifiers**: active gas leaks, downed power lines, or collapsed bridges contribute an additional 10 points.*
- *And fifth, a **Time Staleness Penalty**: if a report remains uncorroborated after 6 hours, its score decays by 2 points per hour.*

*This produces an objective score categorized into four clear urgency bands: Low, Medium, High, and Critical. Every point is completely transparent and auditable.*

### [Slide 6: Command & Control Center Dashboard]
*This score powers our Command & Control dashboard. Built for incident commanders, the interface sorts incoming incidents dynamically by descending CPS score. Responders instantly see high-priority life-and-death crises pinned to the top of the queue.*

*The dashboard integrates an interactive Leaflet GIS map with hazard radius circles, casualty badges, and live status markers. Dispatchers can review incoming triage notes, verify reports, assign emergency units, and transition incidents from 'Pending' to 'Dispatched' and 'Resolved' with instantaneous WebSocket synchronization.*

### [Slide 7: Digital Twin Simulation & Predictive Analytics]
*Furthermore, CrisisMind 3.0 goes beyond reactive response with our **Digital Twin Simulation Engine**.*

*During large disasters, commanders face resource starvation: they have 5 ambulances and 20 critical locations. Our agent-based simulation models the physical spread of floodwaters or structural fires alongside asset travel latencies. It generates predictive curves showing exactly when medical or rescue resources will be exhausted and how delayed response exponentially worsens casualty outcomes.*

*This allows municipal agencies to rehearse response strategies and requisition mutual aid from neighboring districts hours before asset exhaustion occurs.*

*To discuss how we made this platform resilient against network collapse and cyberattacks, and to share our testing evidence, I now invite Vaishnavi Thamke."*

---

## Part 4: Resilience, Cybersecurity, Empirical Testing & Demonstration Hand-Off
**Speaker:** Vaishnavi Thamke  
**Duration:** ~3.5 Minutes (Slides 8–12)

### [Slide 8: Offline-First Engineering & Network Resilience]
*"Thank you, Sanskruti. Respected committee, software is only as good as its reliability under catastrophic conditions.*

*When cyclones or earthquakes tear down cellular infrastructure, CrisisMind 3.0 does not crash. Using Progressive Web App architecture and browser IndexedDB, our client queues distress reports locally when offline. When connectivity is restored, a background synchronization engine replays these reports in FIFO order.*

*To prevent network retries from creating duplicate dispatches, we engineered cryptographic idempotency. Every report receives a unique UUIDv4 key; if the server receives the same report twice, it detects the key and cached body hash, returning the original response without double-booking rescue units.*

### [Slide 9: Cybersecurity Architecture: Controls SEC-01 to SEC-07]
*Because emergency platforms are high-value targets for sabotage, we engineered a rigorous defense-in-depth security perimeter:*
- *Under **SEC-01**, we eliminated insecure local storage tokens. Authentication uses `HttpOnly`, `SameSite=Lax`, `Secure` cookies paired with signed `HMAC-SHA256` CSRF tokens.*
- *In our Phase 6C Batch 6 hardening, we resolved **Cross-Site WebSocket Hijacking (CSWSH)** by enforcing strict origin validation before accepting WebSocket handshakes.*
- *Under **SEC-04**, we enforced strict Role-Based Access Control, locking simulation endpoints strictly to authorized administrators.*
- *Under **SEC-05**, token revocation is backed by a persistent SQLite table, ensuring that logged-out sessions remain invalidated even if the server is rebooted.*
- *And under **SEC-06**, a persistent sliding-window rate limiter prevents automated denial-of-service floods.*

### [Slide 10: Empirical Verification & Testing Results]
*We validated every single claim through comprehensive empirical testing:*
- *Our full Pytest backend suite ran **469 tests with a 100% pass rate** in 32.64 seconds.*
- *Our specialized security regression suite executed **80 tests across all SEC controls with zero failures**.*
- *Our frontend passed **Oxlint static code analysis with 0 errors and 0 warnings** across 56 files, and compiled a production Vite build in 1.56 seconds.*
- *And critically, in our Phase 7C.1 safety verification, we empirically proved that our demonstration environment runs against an isolated sandbox database, preserving our production database SHA-256 hash and 155 baseline records with 100% cryptographic integrity.*

### [Slide 11 & 12: Live Demonstration & Conclusion]
*We are now ready to demonstrate CrisisMind 3.0 live across five key scenarios:*
1. *Multilingual voice recording in Marathi,*
2. *Human-in-the-loop entity verification,*
3. *Real-time CPS escalation on the Command Dashboard,*
4. *Digital Twin flood ingress simulation, and*
5. *Offline queue caching and automated background synchronization.*

*Please allow us to switch to the live demonstration screen."*

---

## Part 5: Live Demonstration Coordination

*(The team transitions seamlessly to the live laptop display. Pranav manages the browser tabs, Swarangi speaks the test audio, Sanskruti narrates the triage score, and Vaishnavi demonstrates the offline toggle).*

- **Pranav:** *"I am opening the Citizen Portal on port 5173, running against our isolated demo database."*
- **Swarangi:** *(Clicks microphone button and speaks Marathi test prompt)*:  
  *"गोदाम क्रमांक ४ ला भीषण आग लागली आहे, ३ कामगार आत अडकले आहेत, तातडीने मदत पाठवा."*  
  *(Audio processes; entities populate in 1.2 seconds)*:  
  *"Notice how the system accurately transcribed the Marathi audio and extracted: Disaster Type: Fire, Location: Godown 4, Casualties: 3, Urgency: Critical. I will now edit the casualty count to 4 to demonstrate human confirmation, and click Submit."*
- **Sanskruti:** *(Switches to Command Dashboard tab)*:  
  *"Instantly, via our WebSocket connection, the incident appears at the top of the commander's queue with a CPS score of 95 in the CRITICAL band. The map renders the incident marker with a 500m hazard perimeter."*
- **Vaishnavi:** *(Opens Chrome DevTools $\rightarrow$ Network $\rightarrow$ Offline)*:  
  *"To prove offline resilience, I sever the network. I submit a new distress report. The UI immediately indicates: 'Saved Offline to IndexedDB'. Now, I restore the network. Within two seconds, the background listener fires, the report synchronizes, and the server confirms receipt with zero data loss."*
- **Pranav:** *"Respected evaluators, that concludes our live demonstration. CrisisMind 3.0 is fully verified, mathematically explainable, and ready for your viva questions."*
