import RunDetail from "./detail";
export const dynamic = "force-dynamic";
export default function Page({params}: {params: {id: string}}) {
  return <RunDetail id={params.id} />;
}
