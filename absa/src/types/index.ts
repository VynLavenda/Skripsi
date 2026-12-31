export type SentimentLabel = 'positive' | 'neutral' | 'negative' | 'undetermined';

export interface PredictionResult {
  text: string;
  method: 'ensemble' | 'lexicon_fallback';
  aspects: {
    aspect: string;
    name: string;
    sentiment: SentimentLabel;
    context: string;
  }[];
  overall_sentiment: SentimentLabel;
  message: string | null;
  method_description: string;
}
