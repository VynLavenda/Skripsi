import type { SentimentLabel } from '@/types';

export const SENTIMENT_COLORS: Record<SentimentLabel, { bg: string; text: string; dot: string; bar: string; solid: string }> = {
  positive: {
    bg: 'bg-emerald-50',
    text: 'text-emerald-700',
    dot: 'bg-emerald-500',
    bar: 'bg-emerald-500',
    solid: 'bg-emerald-500 text-white',
  },
  neutral: {
    bg: 'bg-amber-50',
    text: 'text-amber-700',
    dot: 'bg-amber-500',
    bar: 'bg-amber-500',
    solid: 'bg-amber-500 text-white',
  },
  negative: {
    bg: 'bg-rose-50',
    text: 'text-rose-700',
    dot: 'bg-rose-500',
    bar: 'bg-rose-500',
    solid: 'bg-rose-500 text-white',
  },
  undetermined: {
    bg: 'bg-slate-100',
    text: 'text-slate-600',
    dot: 'bg-slate-400',
    bar: 'bg-slate-400',
    solid: 'bg-slate-400 text-white',
  },
};

export const MODEL_COLORS: Record<string, { bg: string; text: string; border: string; hex: string }> = {
  bilstm: { bg: 'bg-sky-50', text: 'text-sky-700', border: 'border-sky-300', hex: '#0ea5e9' },
  indobert: { bg: 'bg-violet-50', text: 'text-violet-700', border: 'border-violet-300', hex: '#8b5cf6' },
  bert: { bg: 'bg-violet-50', text: 'text-violet-700', border: 'border-violet-300', hex: '#8b5cf6' },
  svm: { bg: 'bg-slate-100', text: 'text-slate-700', border: 'border-slate-300', hex: '#64748b' },
};

export const DATASET_COLORS: Record<number, { hex: string; bg: string; text: string }> = {
  0: { hex: '#2563eb', bg: 'bg-blue-50', text: 'text-blue-700' },
  1: { hex: '#059669', bg: 'bg-emerald-50', text: 'text-emerald-700' },
  2: { hex: '#d97706', bg: 'bg-amber-50', text: 'text-amber-700' },
};
