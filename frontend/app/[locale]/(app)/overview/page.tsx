import { Overview } from "@/features/overview/overview";

// Client-gated page (see the (app) layout): opt out of instant-navigation validation.
export const instant = false;

export default function OverviewPage() {
  return <Overview />;
}
