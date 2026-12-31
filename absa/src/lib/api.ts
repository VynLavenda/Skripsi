import type { PredictionResult } from '@/types';

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000/api').replace(/\/$/, '');

export interface DatasetStatus {
  id: string;
  name: string;
  source: string;
  text_column: string;
  label_column: string;
  rating_column: string;
  columns: string[];
  available: boolean;
  label_available: boolean;
  total_reviews: number | null;
  missing_text_rows: number | null;
  missing_label_rows: number | null;
  processed: boolean;
  processed_reviews: number;
  note: string | null;
}

export interface ModelStatus {
  dataset_id: string;
  id: string;
  name: string;
  family: string;
  available: boolean;
  status: string;
  reason: string;
  needs_xlmr: boolean;
  uses_xlmr: boolean;
}

export interface BatchAnalytics {
  dataset_id: string;
  batch_status: 'completed';
  validation_status: 'passed' | 'failed' | 'not_available';
  method: string;
  model_name: string | null;
  total_rows: number;
  processed_reviews: number;
  error_count: number;
  missing_text_rows: number;
  missing_label_rows: number | null;
  label_available: boolean;
  overall_sentiment_source: string;
  source_label_distribution: Record<string, number>;
  aspect_covered_reviews: number;
  aspect_coverage: number;
  aspect_mentions: number;
  overall_sentiment_distribution: Record<string, number>;
  aspect_sentiment_distribution: Record<string, number>;
  output_csv: string;
  review_output_csv: string;
}

export interface ExperimentMetric {
  dataset_id: string;
  model_id: string;
  model_name: string;
  accuracy: number;
  precision?: number | null;
  recall?: number | null;
  macro_f1: number;
  metric_scope: 'overall_sentiment_classification';
  experiment_stage: 'final_comparison' | 'earlier_comparison' | 'notebook_comparison';
  source_notebook: string;
  source_cell_index: number;
  source_execution_count: number | null;
  confusion_matrix?: {
    labels: string[];
    matrix: number[][];
    source_cell_index: number;
    source_execution_count: number | null;
  };
}

export interface ConfusionMatrixResult {
  available: boolean;
  dataset_id: string;
  model_name: string;
  labels: string[];
  matrix: number[][];
  message?: string;
  total?: number;
}

export interface DatasetReviewSample {
  review_id: string;
  review_text: string;
  label: string;
  source_label: string;
}

export interface DatasetReviewSamples {
  dataset_id: string;
  sentiment: string;
  label: string;
  count: number;
  reviews: DatasetReviewSample[];
}

export interface RawDatasetRows {
  dataset_id: string;
  columns: string[];
  total_rows: number;
  offset: number;
  limit: number;
  rows: Array<Record<string, string | null>>;
}

export interface AbsaEvaluationStatus {
  dataset_id: string;
  template_available: boolean;
  template_name: string | null;
  sample_count: number;
  annotation_row_count: number;
  complete_sample_count: number;
  annotation_status_counts: Record<string, number>;
  evaluation_status: 'evaluated' | 'not_evaluated' | 'stale';
  report: {
    aspect_extraction: {
      status: string;
      unit_count: number;
      micro: { precision: number; recall: number; f1: number } | null;
      macro_over_five_aspects: { precision: number; recall: number; f1: number; aspect_count: number } | null;
    } | null;
    aspect_sentiment_classification: {
      status: string;
      unit_count: number;
      micro: { macro_precision: number; macro_recall: number; macro_f1: number } | null;
    } | null;
    end_to_end_aspect_sentiment: {
      status: string;
      support_gold_present_aspects: number;
      predicted_present_aspects: number;
      exact_aspect_and_sentiment_matches: number;
      precision: number | null;
      recall: number | null;
      f1: number | null;
    } | null;
    complete_sample_count: number;
  } | null;
}

export interface WordCloudEntry {
  word: string;
  count: number;
}

export interface DatasetWordCloud {
  dataset_id: string;
  dataset_name: string;
  dataset_label: string;
  total_reviews: number;
  labeled_reviews: number;
  unique_words: number;
  overall: WordCloudEntry[];
  positive: WordCloudEntry[];
  negative: WordCloudEntry[];
  neutral: WordCloudEntry[];
  label_available: boolean;
  note: string | null;
}

export interface AspectCooccurrencePair {
  aspects: [string, string];
  count: number;
  percentage: number;
}

export interface AspectCooccurrences {
  dataset_id: string;
  aspects: string[];
  total_reviews_with_aspects: number;
  reviews_with_multiple_aspects: number;
  denominator: string;
  matrix: Record<string, Record<string, number>>;
  pairs: AspectCooccurrencePair[];
  highest_pair: AspectCooccurrencePair | null;
  source: string;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...init?.headers },
    });
  } catch {
    throw new Error(`Backend SENTIMIND tidak dapat dihubungi di ${API_BASE_URL}.`);
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { detail?: string } | null;
    throw new Error(body?.detail ?? `Permintaan API gagal (${response.status}).`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string }>('/health'),
  datasets: () => request<DatasetStatus[]>('/datasets'),
  models: (datasetId?: string) =>
    request<{ models: ModelStatus[] }>(`/models${datasetId ? `?dataset_id=${encodeURIComponent(datasetId)}` : ''}`),
  experiments: (datasetId?: string) =>
    request<{ scope: string; results: ExperimentMetric[]; source: string }>(
      `/experiments${datasetId ? `?dataset_id=${encodeURIComponent(datasetId)}` : ''}`,
    ),
  confusionMatrix: (datasetId: string, modelId?: string) => request<ConfusionMatrixResult>(
    `/experiments/confusion-matrix?dataset_id=${encodeURIComponent(datasetId)}${modelId ? `&model_id=${encodeURIComponent(modelId)}` : ''}`,
  ),
  datasetReviews: (datasetId: string, sentiment: 'positive' | 'neutral' | 'negative') => request<DatasetReviewSamples>(
    `/datasets/reviews?dataset_id=${encodeURIComponent(datasetId)}&sentiment=${encodeURIComponent(sentiment)}`,
  ),
  rawDataset: (datasetId: string, offset = 0, limit = 500) => request<RawDatasetRows>(
    `/datasets/raw?dataset_id=${encodeURIComponent(datasetId)}&offset=${offset}&limit=${limit}`,
  ),
  absaEvaluationStatus: () => request<AbsaEvaluationStatus[]>('/absa-evaluation/status'),
  analytics: (datasetId: string) => request<BatchAnalytics>(`/analytics/${encodeURIComponent(datasetId)}`),
  aspectCooccurrences: (datasetId = 'd1') => request<AspectCooccurrences>(
    `/analytics/aspect-cooccurrences?dataset_id=${encodeURIComponent(datasetId)}`,
  ),
  wordCloud: (datasetId = 'all') => request<DatasetWordCloud>(`/datasets/wordcloud?dataset_id=${encodeURIComponent(datasetId)}`),
  wordcloud: (datasetId = 'all') => request<DatasetWordCloud>(`/datasets/wordcloud?dataset_id=${encodeURIComponent(datasetId)}`),
  analyze: (body: { text: string }) => request<PredictionResult>('/analyze', {
    method: 'POST',
    body: JSON.stringify(body),
  }),
};
