import { Link, useLocation } from 'react-router-dom';
import {
  BookOpen,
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

export function CategorySidebar({
  categories,
  activeSlug,
}: {
  categories: Category[];
  activeSlug?: string;
}) {
  return (
    <aside className="hidden lg:block w-[230px] shrink-0">
      <div className="bm-card p-3 sticky top-[88px]">
        <h2 className="text-xs font-bold uppercase tracking-wider text-bm-text-muted px-2.5 pb-2">
          Danh mục sản phẩm
        </h2>
        <nav aria-label="Danh mục sản phẩm" className="space-y-0.5">
          {categories.map((cat) => {
            const active = activeSlug === cat.slug;
            return (
              <Link
                key={cat.id}
                to={`/danh-muc/${cat.slug}`}
                className={`flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-sm transition-colors ${
                  active
                    ? 'bg-bm-bg-soft text-bm-primary font-semibold'
                    : 'text-bm-text hover:bg-bm-bg hover:text-bm-primary'
                }`}
              >
                <span
                  className={`w-7 h-7 rounded-lg flex items-center justify-center shrink-0 ${
                    active ? 'bg-bm-primary text-white' : 'bg-bm-bg-soft text-bm-primary'
                  }`}
                >
                  <CategoryIcon name={cat.icon_name} className="h-4 w-4" />
                </span>
                <span className="truncate">{cat.name}</span>
              </Link>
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
        <nav className="p-3 space-y-1 overflow-y-auto flex-1">
          {categories.map((cat) => {
            const active = location.pathname === `/danh-muc/${cat.slug}`;
            return (
              <Link
                key={cat.id}
                to={`/danh-muc/${cat.slug}`}
                onClick={onClose}
                className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm ${
                  active ? 'bg-bm-bg-soft text-bm-primary font-semibold' : 'text-bm-text hover:bg-bm-bg'
                }`}
              >
                <span className="w-8 h-8 rounded-lg bg-bm-bg-soft text-bm-primary flex items-center justify-center">
                  <CategoryIcon name={cat.icon_name} className="h-4 w-4" />
                </span>
                <span>{cat.name}</span>
              </Link>
            );
          })}
        </nav>
      </div>
    </div>
  );
}
