import LegalPage from "./LegalPage";

export default function PrivacyPage() {
  return <LegalPage title="Privacy notice" updated="22 December 2026">
    <p>Njira processes information needed to match a driver with a shipper's available load and complete a reservation. This includes caller phone number, spoken route/capacity/date details, load details, reservation records and SMS delivery metadata.</p>
    <h2>How information is used</h2><p>Information is used to operate calls, search the marketplace, reserve a load after explicit driver confirmation, send the two reservation messages, provide operator support and protect the service against misuse.</p>
    <h2>Voice and AI processing</h2><p>Calls use Twilio ConversationRelay for speech recognition and synthesis. A bounded text extraction request may be sent to Google's Gemini service. The application does not intentionally store call audio or full transcripts. Third-party providers process data under their own service terms.</p>
    <h2>Sharing</h2><p>After a reservation, the driver receives the load and shipper contact details. The shipper receives the driver's contact number and load reservation notice. Operators and providers may access data only as needed to run and secure the service.</p>
    <h2>Retention and security</h2><p>Call, reservation and message records are stored in the marketplace database. Redis session state expires after the configured session TTL. Retention periods and deletion procedures must be configured by the operator before production use. Njira uses authentication, access controls and transport security, but no online service can promise absolute security.</p>
    <h2>Your choices</h2><p>Do not call or post information you are not authorized to share. For a privacy request, contact the service operator using the contact details supplied with the service. This notice must be reviewed by local counsel and updated with the operating entity's legal identity before public launch.</p>
  </LegalPage>;
}
