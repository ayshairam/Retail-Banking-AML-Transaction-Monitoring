import { Link } from "react-router-dom";
import { Button } from "../../components/ui";
import { useAuth, homeFor } from "../../context/AuthContext";

export default function NotFound({ forbidden }) {
  const { user } = useAuth();
  return (
    <div className="max-w-xl mx-auto px-5 py-24 text-center">
      <p className="eyebrow">{forbidden ? "403" : "404"}</p>
      <h1 className="text-[30px] font-bold mt-2">{forbidden ? "You don't have access to this page" : "Page not found"}</h1>
      <p className="text-muted mt-3">{forbidden ? "Your role does not permit this area. If you think this is a mistake, contact an administrator." : "The page you're looking for doesn't exist or has moved."}</p>
      <Link to={user ? homeFor(user) : "/"} className="inline-block mt-8"><Button>{user ? "Back to my workspace" : "Go to home page"}</Button></Link>
    </div>
  );
}
