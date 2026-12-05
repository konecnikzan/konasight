import { DepartmentsSettings } from "@/features/departments/departments-settings";

// Client-gated page (see the (app) layout): opt out of instant-navigation validation.
export const instant = false;

export default function Page() {
  return <DepartmentsSettings />;
}
