# Twilio Voice AI Hackathon — submission notes

**Prepared:** 26 December 2026  
**Selected track:** Track 1 — The Voice AI Agent

## Project description draft

**Njira turns a driver's empty return journey into a freight-search conversation over an ordinary phone call.**

Truck drivers across selected East African freight corridors often need to find their next load while on the road, where a web marketplace or lengthy form is inconvenient. Njira is a voice-first return-load matching assistant: a driver calls, describes where the truck is, where it is heading, its carrying capacity and when it can collect cargo. Njira searches operator-listed freight, reads a suitable offer aloud and asks the driver to confirm before reserving it.

The phone experience is powered by **Twilio Voice and ConversationRelay**. Twilio manages the live call, speech recognition, speech synthesis and conversational turn-taking. ConversationRelay connects the call to Njira's FastAPI WebSocket agent. The agent uses Gemini-assisted extraction, with deterministic parsing as a fallback, to collect explicit search details. PostgreSQL—not the language model—is the source of truth for freight inventory, availability and reservations. A booking is written transactionally, then Twilio Messaging sends reservation details to the driver and shipper through a durable SMS outbox.

Freight operators use a web dashboard to manage listings, reservations, calls, SMS delivery, consent and operational exceptions. When no suitable listing exists, the agent can ask the driver for explicit permission to receive a later SMS alert.

Njira is focused on selected towns and routes in Uganda, Kenya, Rwanda and Tanzania. The current voice flow is English-language; it does not claim complete road coverage, multilingual support or measured fuel/emissions savings. The goal is to make return-load discovery more accessible and reduce avoidable empty journeys, with real-world impact to be measured after deployment.

## Requirement-to-project comparison

| Hackathon requirement | Current evidence | Submission status |
|---|---|---|
| Real-time interactive voice agent | Twilio Voice webhook, ConversationRelay TwiML, signed WSS endpoint and guided call workflow are implemented in source. | **Code present; live-call verification still required.** |
| Use an eligible Twilio voice stack | The project uses ConversationRelay, one of the explicitly supported options. | **Aligned.** |
| Agent performs real work | It searches database-backed freight listings and asks for explicit booking confirmation; it is not just a character or open-ended chatbot. | **Aligned with Track 1.** |
| Written project description | Draft above; the README provides matching technical detail. | **Prepared; paste/reconcile in Devpost.** |
| Public source repository | The repository is currently private. The default branch is main. | **Blocking.** Make it public only after the release branch is reviewed and a Git-history secret scan is completed. |
| Open-source license visible at repository root | The complete MIT LICENSE text is now on the release branch. The default branch still has the previous incomplete copy, and GitHub currently reports NOASSERTION. | **Pending PR merge and GitHub re-detection.** |
| Public demo video under 3 minutes | docs/demo-script.md outlines a roughly 2:40 cut, with the live call in the first 12 seconds. No public YouTube recording is currently linked. | **Blocking.** Record and publish the real call; add its public YouTube URL to Devpost. |
| Judge testing access | No public hosted trigger, judge phone number, or test dashboard URL/credentials are configured in the checked-in environment template. | **Blocking.** Provision a reachable HTTPS/WSS deployment and a phone number or hosted outbound-call trigger. Provide safe test credentials separately in Devpost if the dashboard requires login. |
| Optional architecture write-up | docs/architecture.md, docs/twilio-setup.md and docs/deployment.md describe the stack and data flow. | **Prepared.** |

## Demo acceptance checklist

- [ ] Use a real, reachable Twilio number or a hosted outbound-call trigger that judges can use without payment or special access.
- [ ] Confirm the Twilio Voice webhook and ConversationRelay WSS endpoint work from an external network.
- [ ] Show the live call within the first 10–15 seconds.
- [ ] Capture route, destination, capacity and pickup date from spoken input.
- [ ] Show an actual listing returned from PostgreSQL, not a scripted or model-invented result.
- [ ] Have the driver explicitly accept the offer.
- [ ] Show the persisted reservation and delivered test SMS messages.
- [ ] Show the operator dashboard briefly.
- [ ] Keep the finished public YouTube video below 3 minutes.
- [ ] Test the public phone/trigger and any judge login from a clean browser/phone before submitting.

## Release and access notes

The checked-in .env.example contains placeholders and empty Twilio/Gemini credentials. Do not commit real credentials, phone numbers belonging to customers, judge passwords, or production secrets. Create dedicated demo accounts and test data, then supply the judge-facing URL, phone number/trigger and any required login details through Devpost's testing-access fields.

The hackathon rules require a public repository and a judge-accessible working project. A code implementation or a local demo script is not a substitute for an externally reachable phone experience. Judge access must remain free and available through the end of the judging period (16 February 2027). The current published schedule lists submissions closing on 25 January 2027 at 5:00 PM Pacific (26 January at 04:00 in Kampala), with judging from 4 February at 9:00 AM Pacific through 16 February at 5:00 PM Pacific.

**Twilio account planning:** the official rules state that ConversationRelay is unavailable on Twilio trial accounts. Eligible entrants may request a USD $25 promo code by 22 January 2027 at 12:00 PM Pacific; availability is first-come, not guaranteed, and the code expires at the submission deadline. Do not assume that a trial account or this build-only credit will keep the agent available for judging. Confirm a usable Twilio account, number and billing/credit arrangement for the full judging window.

The authenticated Devpost edit page was not readable by the repository audit, so this document is a submission draft and checklist; it does not assert that the current Devpost text or testing fields have already been updated.
