import LegalPage from "./LegalPage";

export default function CookiesPage() {
  return <LegalPage title="Cookie and storage notice" updated="22 December 2026">
    <p>The Njira dashboard uses browser session storage to keep the operator's short-lived access token for the current browser tab session. The current application does not intentionally set advertising or cross-site tracking cookies.</p>
    <h2>Essential storage</h2><p>Session storage supports authenticated dashboard navigation. Clearing browser storage or closing the tab removes the locally stored token; the server-side token also expires after its configured lifetime.</p>
    <h2>Third-party services</h2><p>Twilio and Google process information when a driver calls or when the agent interprets speech. Their websites and services may use their own cookies or similar technologies under their respective notices.</p>
    <h2>Control</h2><p>You can clear site data from your browser settings. Removing the access token will sign the dashboard operator out. This notice should be updated if analytics, chat widgets or other browser storage are introduced.</p>
  </LegalPage>;
}
