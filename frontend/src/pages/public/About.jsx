import InfoPage, { Section } from "./InfoPage";

export default function About() {
  return (
    <InfoPage eyebrow="About CBA (independent demo)" title="A bank that can explain every decision it makes"
      intro="CBA – Commonwealth Bank Australia is an independent academic portfolio project (not affiliated with or endorsed by Commonwealth Bank of Australia) that shows how a modern retail bank can combine digital banking with real-time financial crime detection, without turning compliance into a black box.">
      <Section title="The problem">
        <p>Banks must spot money laundering among millions of ordinary transactions. Fixed rules alone produce many false alarms, while opaque models are hard to justify to regulators and customers. Investigators lose time gathering evidence from several systems.</p>
      </Section>
      <Section title="Our approach">
        <p>Every transaction passes through configurable detection rules, an explainable risk score and a machine learning model <em>before</em> funds move. When something looks unusual, an alert collects the evidence in one place, and a locally hosted language model helps investigators write up their findings. People make every decision; the system records why.</p>
      </Section>
      <Section title="Who uses it">
        <ul className="list-disc pl-5 space-y-1">
          <li><strong>Customers</strong> manage accounts, move money, pay bills and download statements.</li>
          <li><strong>Bank employees (AML analysts)</strong> triage alerts, search customers and investigate activity.</li>
          <li><strong>Compliance officers</strong> close alerts, hold or release transactions, freeze accounts and review AI reports.</li>
          <li><strong>Administrators</strong> configure AML rules, location risk, users and system thresholds without changing code.</li>
        </ul>
      </Section>
      <Section title="Technology">
        <p>React and Tailwind CSS on the front end; Python FastAPI, MongoDB and scikit-learn on the back end; Ollama for generative AI; Pandas and PySpark for data engineering; Docker and AWS (EC2, S3, Lambda, IAM, CloudWatch) for deployment.</p>
      </Section>
      <Section title="About the data">
        <p>The demo environment contains synthetic customers and transactions generated for this project. They are labelled as synthetic throughout the application. No real personal or financial data is used.</p>
      </Section>
    </InfoPage>
  );
}
