"use client";

const CATEGORY_COLORS: Record<string, string> = {
  "Capital Expenditure": "bg-purple-100 text-purple-800",
  "Cloud Infrastructure": "bg-blue-100 text-blue-800",
  Travel: "bg-green-100 text-green-800",
  "Meals & Entertainment": "bg-orange-100 text-orange-800",
  "Office Supplies": "bg-gray-100 text-gray-800",
  "Professional Services": "bg-indigo-100 text-indigo-800",
  Payroll: "bg-red-100 text-red-800",
  Utilities: "bg-teal-100 text-teal-800",
  Marketing: "bg-pink-100 text-pink-800",
  "Software & Subscriptions": "bg-cyan-100 text-cyan-800",
  Insurance: "bg-amber-100 text-amber-800",
  "Rent & Facilities": "bg-lime-100 text-lime-800",
  Uncategorized: "bg-slate-100 text-slate-600",
};

interface CategoryBadgeProps {
  category: string | null;
}

export function CategoryBadge({ category }: CategoryBadgeProps) {
  const cat = category || "Uncategorized";
  const colors = CATEGORY_COLORS[cat] || CATEGORY_COLORS["Uncategorized"];

  return (
    <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium ${colors}`}>
      {cat}
    </span>
  );
}
