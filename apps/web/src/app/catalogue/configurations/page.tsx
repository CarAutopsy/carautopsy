import CatalogueClient from "../../../components/CatalogueClient";

export const dynamic = "force-dynamic";

export default async function CataloguePage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const raw = await searchParams;
  const get = (key: string) => (Array.isArray(raw[key]) ? raw[key]?.[0] : raw[key]) || "";
  const pageParam = Number.parseInt(get("page"), 10);
  return (
    <CatalogueClient
      initialQuery={get("q")}
      initialMake={get("make")}
      initialModel={get("model")}
      initialPowertrain={get("powertrain")}
      initialBodyStyle={get("body_style")}
      initialPage={Number.isFinite(pageParam) && pageParam > 0 ? pageParam : 0}
    />
  );
}

