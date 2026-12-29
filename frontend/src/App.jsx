import { lazy, Suspense } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAuth, homeFor, STAFF_ROLES } from "./context/AuthContext";
import PublicLayout from "./components/layout/PublicLayout";
import AppShell from "./components/layout/AppShell";
import { BrandLoader } from "./components/BrandLoader";

const P = (f) => lazy(f);
// public
const Landing = P(() => import("./pages/public/Landing"));
const About = P(() => import("./pages/public/About"));
const Features = P(() => import("./pages/public/Features"));
const SecurityTrust = P(() => import("./pages/public/SecurityTrust"));
const Login = P(() => import("./pages/public/Login"));
const Register = P(() => import("./pages/public/Register"));
const ForgotPassword = P(() => import("./pages/public/ForgotPassword"));
const ResetPassword = P(() => import("./pages/public/ResetPassword"));
const NotFound = P(() => import("./pages/public/NotFound"));
// customer
const CustDashboard = P(() => import("./pages/customer/Dashboard"));
const Insights = P(() => import("./pages/customer/Insights"));
const Accounts = P(() => import("./pages/customer/Accounts"));
const AccountDetail = P(() => import("./pages/customer/AccountDetail"));
const MoveMoney = P(() => import("./pages/customer/MoveMoney"));
const Beneficiaries = P(() => import("./pages/customer/Beneficiaries"));
const CustTransactions = P(() => import("./pages/customer/Transactions"));
const CustTransactionDetail = P(() => import("./pages/customer/TransactionDetail"));
const Statements = P(() => import("./pages/customer/Statements"));
const Profile = P(() => import("./pages/customer/Profile"));
const Notifications = P(() => import("./pages/shared/Notifications"));
const SecuritySettings = P(() => import("./pages/shared/SecuritySettings"));
const Assistant = P(() => import("./pages/shared/Assistant"));
// staff
const Overview = P(() => import("./pages/staff/Overview"));
const Monitoring = P(() => import("./pages/staff/Monitoring"));
const Network = P(() => import("./pages/staff/Network"));
const CasesPage = P(() => import("./pages/staff/Cases"));
const CaseDetail = P(() => import("./pages/staff/CaseDetail"));
const AdminOverview = P(() => import("./pages/admin/AdminOverview"));
const Alerts = P(() => import("./pages/staff/Alerts"));
const AlertDetail = P(() => import("./pages/staff/AlertDetail"));
const Queue = P(() => import("./pages/staff/Queue"));
const TxnExplorer = P(() => import("./pages/staff/TransactionExplorer"));
const StaffTxnDetail = P(() => import("./pages/staff/TransactionDetail"));
const CustomerSearch = P(() => import("./pages/staff/CustomerSearch"));
const CustomerDetail = P(() => import("./pages/staff/CustomerDetail"));
const CustomerRisk = P(() => import("./pages/staff/CustomerRiskProfile"));
const StaffAccount = P(() => import("./pages/staff/AccountDetail"));
const RiskAnalytics = P(() => import("./pages/staff/RiskAnalytics"));
const AIReports = P(() => import("./pages/staff/AIReports"));
const AIReportDetail = P(() => import("./pages/staff/AIReportDetail"));
const PromptLab = P(() => import("./pages/staff/PromptLab"));
const MLModels = P(() => import("./pages/staff/MLModels"));
const DataETL = P(() => import("./pages/staff/DataETL"));
// admin
const Rules = P(() => import("./pages/admin/Rules"));
const Locations = P(() => import("./pages/admin/Locations"));
const Audit = P(() => import("./pages/admin/Audit"));
const Users = P(() => import("./pages/admin/Users"));
const SystemSettings = P(() => import("./pages/admin/SystemSettings"));

function Guard({ roles, children }) {
  const { user, loading } = useAuth();
  const loc = useLocation();
  if (loading) return <BrandLoader label="Checking your session…" />;
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname }} />;
  if (roles && !roles.includes(user.role)) return <Navigate to="/forbidden" replace />;
  return children;
}

function GuestOnly({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <BrandLoader />;
  return user ? <Navigate to={homeFor(user)} replace /> : children;
}

const COMPLIANCE = ["COMPLIANCE_OFFICER", "ADMIN"];

export default function App() {
  return (
    <Suspense fallback={<BrandLoader />}>
      <Routes>
        <Route element={<PublicLayout />}>
          <Route index element={<Landing />} />
          <Route path="about" element={<About />} />
          <Route path="features" element={<Features />} />
          <Route path="security" element={<SecurityTrust />} />
          <Route path="forbidden" element={<NotFound forbidden />} />
        </Route>
        <Route path="login" element={<GuestOnly><Login /></GuestOnly>} />
        <Route path="register" element={<GuestOnly><Register /></GuestOnly>} />
        <Route path="forgot-password" element={<ForgotPassword />} />
        <Route path="reset-password" element={<ResetPassword />} />

        <Route path="app" element={<Guard roles={["CUSTOMER"]}><AppShell variant="customer" /></Guard>}>
          <Route index element={<CustDashboard />} />
          <Route path="insights" element={<Insights />} />
          <Route path="accounts" element={<Accounts />} />
          <Route path="accounts/:id" element={<AccountDetail />} />
          <Route path="deposit" element={<MoveMoney kind="deposit" />} />
          <Route path="withdraw" element={<MoveMoney kind="withdraw" />} />
          <Route path="transfer" element={<MoveMoney kind="transfer" />} />
          <Route path="pay" element={<MoveMoney kind="payment" />} />
          <Route path="beneficiaries" element={<Beneficiaries />} />
          <Route path="transactions" element={<CustTransactions />} />
          <Route path="transactions/:id" element={<CustTransactionDetail />} />
          <Route path="statements" element={<Statements />} />
          <Route path="assistant" element={<Assistant variant="customer" />} />
          <Route path="notifications" element={<Notifications />} />
          <Route path="profile" element={<Profile />} />
          <Route path="security" element={<SecuritySettings />} />
        </Route>

        <Route element={<Guard roles={STAFF_ROLES}><AppShell variant="staff" /></Guard>}>
          <Route path="compliance" element={<Overview />} />
          <Route path="compliance/monitoring" element={<Monitoring />} />
          <Route path="compliance/network" element={<Network />} />
          <Route path="compliance/cases" element={<CasesPage />} />
          <Route path="compliance/cases/:id" element={<CaseDetail />} />
          <Route path="compliance/alerts" element={<Alerts />} />
          <Route path="compliance/alerts/:id" element={<AlertDetail />} />
          <Route path="compliance/queue" element={<Queue />} />
          <Route path="compliance/transactions" element={<TxnExplorer />} />
          <Route path="compliance/transactions/:id" element={<StaffTxnDetail />} />
          <Route path="compliance/customers" element={<CustomerSearch />} />
          <Route path="compliance/customers/:id" element={<CustomerDetail />} />
          <Route path="compliance/customers/:id/risk" element={<CustomerRisk />} />
          <Route path="compliance/accounts/:id" element={<StaffAccount />} />
          <Route path="compliance/analytics" element={<RiskAnalytics />} />
          <Route path="compliance/assistant" element={<Assistant variant="staff" />} />
          <Route path="compliance/reports" element={<AIReports />} />
          <Route path="compliance/reports/:id" element={<AIReportDetail />} />
          <Route path="compliance/prompt-lab" element={<PromptLab />} />
          <Route path="compliance/ml" element={<MLModels />} />
          <Route path="compliance/data" element={<Guard roles={COMPLIANCE}><DataETL /></Guard>} />
          <Route path="compliance/notifications" element={<Notifications />} />
          <Route path="compliance/security" element={<SecuritySettings />} />
          <Route path="admin" element={<Guard roles={["ADMIN"]}><AdminOverview /></Guard>} />
          <Route path="admin/rules" element={<Guard roles={COMPLIANCE}><Rules /></Guard>} />
          <Route path="admin/locations" element={<Guard roles={COMPLIANCE}><Locations /></Guard>} />
          <Route path="admin/audit" element={<Guard roles={COMPLIANCE}><Audit /></Guard>} />
          <Route path="admin/users" element={<Guard roles={["ADMIN"]}><Users /></Guard>} />
          <Route path="admin/settings" element={<Guard roles={["ADMIN"]}><SystemSettings /></Guard>} />
        </Route>
        <Route path="*" element={<PublicLayout />}><Route path="*" element={<NotFound />} /></Route>
      </Routes>
    </Suspense>
  );
}
