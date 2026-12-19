import { ArticleFeed } from "@/components/ArticleFeed";

export default function EntrepreneurshipPage() {
  return (
    <ArticleFeed
      category="entrepreneurship"
      title="Entrepreneurship"
      subcategories={[
        "Startup Funding",
        "Acquisitions",
        "Venture Capital",
        "Founder Stories",
        "New Businesses",
        "Business Models",
      ]}
    />
  );
}
