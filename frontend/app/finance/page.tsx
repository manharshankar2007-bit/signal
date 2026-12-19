import { ArticleFeed } from "@/components/ArticleFeed";

export default function FinancePage() {
  return (
    <ArticleFeed
      category={["finance", "india"]}
      title="Finance & Markets"
      subcategories={[
        "Indian Markets",
        "Global Markets",
        "IPOs",
        "Companies",
        "Commodities",
        "Macroeconomics",
        "Corporate Results",
        "Regulatory Developments",
      ]}
    />
  );
}
