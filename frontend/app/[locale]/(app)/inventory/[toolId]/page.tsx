import { ToolDetail } from "@/features/inventory/tool-detail";

// Client-gated page (see the (app) layout): opt out of instant-navigation validation.
export const instant = false;

export default async function Page({ params }: PageProps<"/[locale]/inventory/[toolId]">) {
  const { toolId } = await params;
  return <ToolDetail toolId={toolId} />;
}
