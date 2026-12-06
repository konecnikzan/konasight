import { ReviewQueue } from "@/features/discovery/review-queue";

// Client-gated page (see the (app) layout): opt out of instant-navigation validation.
export const instant = false;

export default function Page() {
  return <ReviewQueue />;
}
