import LegalPage from "./LegalPage";

export default function ContactPage() {
  return <LegalPage title="Contact the Njira operator" updated="22 December 2026">
    <p>For help with a listed load, a reservation or an SMS, contact the Njira operator using the verified support details provided when the service was introduced to your organisation.</p>
    <h2>Privacy and data requests</h2><p>Ask the service operator for its designated privacy contact and provide the date and approximate time of the call. Do not send passwords, Twilio credentials or unnecessary personal information in a support request.</p>
    <h2>Operator setup required</h2><p>The public support email, operating entity name, physical/business address and support hours have not yet been configured in this repository. The operator must publish verified contact details here before the service is opened to external drivers or shippers.</p>
  </LegalPage>;
}
