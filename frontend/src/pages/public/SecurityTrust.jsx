import InfoPage, { Section } from "./InfoPage";

export default function SecurityTrust() {
  return (
    <InfoPage eyebrow="Security & trust" title="Built so that sensitive actions are protected and provable"
      intro="These are the controls implemented in the CBA demo platform. They are enforced by the server on every request, not just hidden in the interface.">
      <Section title="Identity and sessions">
        <ul className="list-disc pl-5 space-y-1">
          <li>Passwords are hashed with Argon2 and must be at least 10 characters with mixed case, a number and a symbol.</li>
          <li>Sessions use signed JSON Web Tokens that expire after 60 minutes. Signing out revokes the token immediately.</li>
          <li>Changing or resetting a password invalidates existing sessions.</li>
          <li>Five failed sign-in attempts lock the account for 15 minutes, and the customer is notified.</li>
          <li>Password reset links are single-use, stored only as hashes and expire after 30 minutes. The response never reveals whether an email is registered.</li>
        </ul>
      </Section>
      <Section title="Authorisation">
        <p>Four roles (customer, employee, compliance officer, administrator) map to an explicit permission matrix checked on every API call. Customers can only ever reach their own accounts and transactions.</p>
      </Section>
      <Section title="Financial integrity">
        <ul className="list-disc pl-5 space-y-1">
          <li>Balance changes and transaction records are written in a single MongoDB multi-document transaction.</li>
          <li>Guarded updates prevent overdrafts even under concurrent requests; idempotency keys prevent duplicate payments.</li>
          <li>High-risk transactions are held, with the funds reserved, until a compliance officer decides.</li>
        </ul>
      </Section>
      <Section title="Privacy and no tipping-off">
        <p>Customers never see internal risk scores, rule names or alert numbers. A transaction under review is described only as "pending a routine review".</p>
      </Section>
      <Section title="Responsible AI">
        <p>The language model runs locally through Ollama, so customer data is not sent to a third-party AI provider. It can only read data retrieved by predefined, read-only queries. Outputs are checked for unverifiable figures, labelled as AI drafts, and must be reviewed by a person.</p>
      </Section>
      <Section title="Infrastructure">
        <p>Secrets are supplied through environment variables, never source code. On AWS, the application uses an IAM role with least-privilege access to one S3 bucket, encrypted objects, CloudWatch logging, and security groups that keep the database private.</p>
      </Section>
    </InfoPage>
  );
}
