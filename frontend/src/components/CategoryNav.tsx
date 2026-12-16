import { Link, useLocation } from 'react-router-dom';
import {
  BookOpen,
  ChevronRight,
  Compass,
  Headphones,
  Home,
  Package,
  Shirt,
  Sparkles,
  X,
} from 'lucide-react';
import type { Category } from '@/types/api';

const ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  Shirt,
  Headphones,
  Home,
  Sparkles,
  Compass,
  BookOpen,
  Package,
};

export function CategoryIcon({ name, className = 'h-4 w-4' }: { name: string; className?: string }) {
  const Icon = ICONS[name] || Package;
  return <Icon className={className} />;
}

export interface CategoryTreeNode {
  category: Category;
  children: Category[];
}

export function buildCategoryTree(categories: Category[]): CategoryTreeNode[] {
  const byId = new Map<number, Category>();
  categories.forEach((c) => byId.set(c.id, c));

  const childrenMap = new Map<number, Category[]>();
  const roots: Category[] = [];

  for (const cat of categories) {
    if (cat.parent_id && byId.has(cat.parent_id)) {
      const list = childrenMap.get(cat.parent_id) ?? [];
      list.push(cat);
      childrenMap.set(cat.parent_id, list);
    } else {
      roots.push(cat);
    }
  }

  return roots.map((category) => ({
    category,
    children: childrenMap.get(category.id) ?? [],
  }));
}

export function CategorySidebar({
  categories,
  activeSlug,
}: {
  categories: Category[];
  activeSlug?: string;
}) {
  const tree = buildCategoryTree(categories);

  return (
    <aside className="hidden lg:block w-[236px] shrink-0">
      <div className="bm-card p-3 sticky top-[88px]">
        <h2 className="text-xs font-semibold text-bm-text-muted px-2.5 pb-2">
          Danh mục sản phẩm
        </h2>
        <nav aria-label="Danh mục sản phẩm" className="space-y-1">
          {tree.map(({ category: cat, children }) => {
            const active = activeSlug === cat.slug;
            const childActive = children.some((ch) => ch.slug === activeSlug);
            return (
              <div key={cat.id} className="space-y-0.5">
                <Link
                  to={`/danh-muc/${cat.slug}`}
                  aria-current={active ? 'page' : undefined}
                  className={`flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-sm transition-colors ${
                    active
                      ? 'bg-bm-bg-soft text-bm-primary font-semibold'
                      : childActive
                      ? 'bg-bm-bg text-bm-primary font-medium'
                      : 'text-bm-text hover:bg-bm-bg hover:text-bm-primary'
                  }`}
                >
                  <span
                    className={`w-7 h-7 rounded-lg flex items-center justify-center shrink-0 ${
                      active || childActive ? 'bg-bm-primary text-white' : 'bg-bm-bg-soft text-bm-primary'
                    }`}
                  >
                    <CategoryIcon name={cat.icon_name} className="h-4 w-4" />
                  </span>
                  <span className="truncate flex-1">{cat.name}</span>
                </Link>
                {children.length > 0 && (
                  <div className="ml-4 pl-2.5 border-l border-bm-border space-y-0.5">
                    {children.map((ch) => {
                      const subActive = activeSlug === ch.slug;
                      return (
                        <Link
                          key={ch.id}
                          to={`/danh-muc/${ch.slug}`}
                          aria-current={subActive ? 'page' : undefined}
                          className={`flex items-center gap-1.5 px-2 py-1.5 rounded-md text-xs transition-colors ${
                            subActive
                              ? 'bg-bm-bg-soft text-bm-primary font-semibold'
                              : 'text-bm-text-muted hover:bg-bm-bg hover:text-bm-text'
                          }`}
                        >
                          <ChevronRight className="h-3 w-3 shrink-0 opacity-70" />
                          <span className="truncate">{ch.name}</span>
                        </Link>
                      );
                    })}
                  </div>
                )}
              </div>
            );
          })}
        </nav>
      </div>
    </aside>
  );
}

export function MobileCategoryDrawer({
  open,
  onClose,
  categories,
}: {
  open: boolean;
  onClose: () => void;
  categories: Category[];
}) {
  const location = useLocation();
  if (!open) return null;
  const tree = buildCategoryTree(categories);

  return (
    <div className="fixed inset-0 z-50 lg:hidden flex">
      <div className="fixed inset-0 bg-bm-text/45" onClick={onClose} />
      <div className="relative z-10 w-72 max-w-[85vw] bg-white h-full shadow-xl flex flex-col">
        <div className="flex items-center justify-between px-4 py-3.5 border-b border-bm-border">
          <span className="font-bold text-bm-text">Danh mục Băng Market</span>
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng danh mục"
            className="p-1.5 rounded-lg hover:bg-bm-bg cursor-pointer"
          >
            <X className="h-5 w-5 text-bm-text-muted" />
          </button>
        </div>
        <nav aria-label="Danh mục di động" className="p-3 space-y-1 overflow-y-auto flex-1">
          {tree.map(({ category: cat, children }) => {
            const active = location.pathname === `/danh-muc/${cat.slug}`;
            return (
              <div key={cat.id} className="space-y-0.5">
                <Link
                  to={`/danh-muc/${cat.slug}`}
                  onClick={onClose}
                  className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm ${
                    active ? 'bg-bm-bg-soft text-bm-primary font-semibold' : 'text-bm-text hover:bg-bm-bg'
                  }`}
                >
                  <span className="w-8 h-8 rounded-lg bg-bm-bg-soft text-bm-primary flex items-center justify-center shrink-0">
                    <CategoryIcon name={cat.icon_name} className="h-4 w-4" />
                  </span>
                  <span className="truncate">{cat.name}</span>
                </Link>
                {children.length > 0 && (
                  <div className="ml-6 pl-3 border-l border-bm-border space-y-0.5">
                    {children.map((ch) => {
                      const subActive = location.pathname === `/danh-muc/${ch.slug}`;
                      return (
                        <Link
                          key={ch.id}
                          to={`/danh-muc/${ch.slug}`}
                          onClick={onClose}
                          className={`flex items-center gap-1.5 px-2.5 py-2 rounded-lg text-xs ${
                            subActive ? 'bg-bm-bg-soft text-bm-primary font-semibold' : 'text-bm-text-muted hover:bg-bm-bg hover:text-bm-text'
                          }`}
                        >
                          <ChevronRight className="h-3.5 w-3.5 shrink-0 opacity-70" />
                          <span className="truncate">{ch.name}</span>
                        </Link>
                      );
                    })}
                  </div>
                )}
              </div>
            );
          })}
        </nav>
      </div>
    </div>
  );
}
