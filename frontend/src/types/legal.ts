export type Persona = 'citizen' | 'advocate';

export interface SourceChunk {
  document_id: string;
  chunk_id: string;
  doc_title: string;
  doc_type: string;
  citation?: string | null;
  act_name?: string | null;
  section?: string | null;
  chapter?: string | null;
  court?: string | null;
  date_of_decision?: string | null;
  chunk_text: string;
  is_good_law: boolean;
  is_active_statute: boolean;
  relevance_score: number;
  notes?: string | null;
  cross_reference_act?: string | null;
  cross_reference_section?: string | null;
}

export interface IncidentTimeline {
  is_pre_july_2024: boolean;
  detected_date?: string | null;
  reason: string;
}

export interface QueryIntent {
  persona: Persona;
  extracted_acts: string[];
  extracted_sections: string[];
  extracted_citations: string[];
  incident_timeline: IncidentTimeline;
  search_query_optimized: string;
  confidence: number;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  intent?: QueryIntent | null;
  sources?: SourceChunk[] | null;
  timestamp: string;
  latencyMs?: number;
  isStreaming?: boolean;
}
