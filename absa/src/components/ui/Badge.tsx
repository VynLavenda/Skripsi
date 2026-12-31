import type { SentimentLabel } from '@/types';
import { SENTIMENT_COLORS } from '@/lib/colors';

interface SentimentBadgeProps {
  label: SentimentLabel;
  size?: 'sm' | 'md';
}

export function SentimentBadge({ label, size = 'sm' }: SentimentBadgeProps) {
  const colors = SENTIMENT_COLORS[label];
  const sizeClass = size === 'sm' ? 'text-xs px-2 py-0.5' : 'text-sm px-3 py-1';
  const labelText = label === 'undetermined'
    ? 'Tidak dapat ditentukan'
    : label === 'positive'
      ? 'Positif'
      : label === 'neutral'
        ? 'Netral'
        : 'Negatif';
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full font-medium ${colors.bg} ${colors.text} ${sizeClass}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${colors.dot}`} />
      <span>{labelText}</span>
    </span>
  );
}

interface ModelBadgeProps {
  modelId: string;
  name: string;
}

export function ModelBadge({ modelId, name }: ModelBadgeProps) {
  const colors: Record<string, string> = {
    bilstm: 'bg-sky-50 text-sky-700 border-sky-200',
    indobert: 'bg-violet-50 text-violet-700 border-violet-200',
    bert: 'bg-violet-50 text-violet-700 border-violet-200',
    svm: 'bg-slate-100 text-slate-600 border-slate-200',
  };
  return (
    <span className={`inline-flex items-center rounded-md border px-2.5 py-1 text-xs font-medium ${colors[modelId] ?? 'bg-slate-100 text-slate-600 border-slate-200'}`}>
      {name}
    </span>
  );
}
