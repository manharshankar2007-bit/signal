import { ArticleFeed } from "@/components/ArticleFeed";

export default function TechnologyPage() {
  return (
    <ArticleFeed
      category="technology"
      title="Technology & AI"
      subcategories={["AI Models", "AI Research", "Product Launches", "Software", "Hardware", "Big Tech", "Open Source"]}
    />
  );
}
