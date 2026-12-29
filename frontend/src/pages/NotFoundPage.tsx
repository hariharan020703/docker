import { Link } from "react-router";
import { Page } from "../components/Page";

export function NotFoundPage() {
  return (
    <Page>
      <h1>There's no page here</h1>
      <p>
        <Link to="/join">Get a token</Link>
      </p>
    </Page>
  );
}
