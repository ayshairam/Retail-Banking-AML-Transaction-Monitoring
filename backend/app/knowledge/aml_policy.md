# CBA (demo) — Internal AML & Transaction Monitoring Policy (project document)

> This policy was written for the CBA – Commonwealth Bank Australia independent academic demo (not affiliated with or endorsed by Commonwealth Bank of Australia). It is modelled on common
> industry practice (risk-based approach, KYC, transaction monitoring, suspicious transaction
> reporting) but it is not legal advice and does not reproduce any regulator's text.

## 1. Purpose
CBA (demo) monitors customer transactions to detect, investigate and report activity that may
indicate money laundering, terrorist financing or other financial crime, while keeping legitimate
banking fast and convenient.

## 2. Risk-based approach
Every customer carries a risk rating (LOW, MEDIUM, HIGH, CRITICAL). Ratings start at LOW after
onboarding and are raised by compliance officers when there is evidence such as confirmed
suspicious alerts, adverse information, politically exposed person (PEP) status, or activity
inconsistent with the declared occupation and income. A rating is never raised or lowered by an
AI system on its own.

## 3. Transaction monitoring
Every transaction is evaluated before funds move:
1. Configurable detection rules are evaluated (large transactions, velocity, structuring,
   high-risk geography, rapid movement of funds, dormant account reactivation, income mismatch,
   high value on new accounts).
2. A machine learning model estimates the probability that the transaction is suspicious.
3. An explainable 0-100 risk score is calculated from seven components: amount (20), velocity
   (15), geography (15), customer profile (10), behaviour versus the customer's own history (10),
   triggered rules (20) and the ML probability (10).
4. An alert is raised if any rule triggers, if the ML probability crosses the configured
   threshold, or if the composite score crosses the alert threshold.
5. If the composite score reaches the hold threshold, the transaction is held and the funds are
   reserved until a compliance officer releases or rejects it.

## 4. Alert handling and service levels
- HIGH and CRITICAL alerts must be reviewed within 48 hours; MEDIUM and LOW within 7 days.
- Analysts (employees) may pick up, comment on and escalate alerts.
- Only compliance officers may close an alert as CLEARED or CONFIRMED_SUSPICIOUS.
- Every decision requires a written rationale, which is stored in the alert history and the
  audit log.
- Alerts with a held transaction cannot be closed until the hold is decided.

## 5. Escalation and reporting
When an investigation concludes that activity is suspicious, the compliance officer marks the
alert CONFIRMED_SUSPICIOUS. The customer's risk rating is raised to at least HIGH and a Suspicious
Transaction Report (STR) is prepared for the Financial Intelligence Unit using the AI-drafted
investigation report as a starting point. The STR is always reviewed and edited by a human
before submission.

## 6. No tipping-off
Staff must never tell a customer that a transaction is being investigated for money laundering.
Customer-facing messages say only that a transaction is "pending a routine review". Customer
screens never show AML risk scores, rule names or alert numbers.

## 7. Account restrictions
Compliance officers may freeze an account when there is a reasonable suspicion that funds are the
proceeds of crime or to prevent further movement during an investigation. A reason is mandatory
and the customer is notified that the account is restricted without disclosing the reason.

## 8. Use of AI and machine learning
AI-generated summaries, reports and chat answers support investigators; they never make
decisions. Analysts must verify every AI statement against the underlying records shown on the
alert page. ML scores are one input among several and are reported with model version and
probability so that decisions can be reproduced.

## 9. Record keeping
Transactions, alerts, investigation notes, AI reports and audit logs are retained so that any
decision can be reconstructed. Audit logs are append-only from the application's perspective.
