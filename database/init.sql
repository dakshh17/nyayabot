-- NyayaBot PostgreSQL + pgvector Schema Initialization
-- Extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS vector;

-- 1. Master Documents Table
CREATE TABLE IF NOT EXISTS legal_documents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    doc_type VARCHAR(50) NOT NULL, -- 'statute', 'constitution', 'sc_judgment', 'hc_judgment'
    title TEXT NOT NULL,
    citation TEXT,
    court VARCHAR(100),
    bench TEXT,
    date_of_decision DATE,
    act_name TEXT,
    is_good_law BOOLEAN DEFAULT TRUE, -- Marked FALSE if overruled or repealed
    is_active_statute BOOLEAN DEFAULT TRUE, -- Marked FALSE for repealed acts (e.g. IPC 1860)
    overruled_by_id UUID REFERENCES legal_documents(id) ON DELETE SET NULL,
    source_url TEXT,
    full_text TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 2. Precedent & Overruling Relationship Graph
CREATE TABLE IF NOT EXISTS precedent_graph (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    citing_doc_id UUID NOT NULL REFERENCES legal_documents(id) ON DELETE CASCADE,
    cited_doc_id UUID NOT NULL REFERENCES legal_documents(id) ON DELETE CASCADE,
    relationship_type VARCHAR(50) NOT NULL, -- 'OVERRULES', 'AFFIRMS', 'DISTINGUISHES', 'REPEALS'
    scope VARCHAR(20) DEFAULT 'FULL', -- 'FULL' vs 'PARTIAL'
    affected_sections TEXT[], -- List of sections/topics affected if scope is PARTIAL
    notes TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT unique_precedent_edge UNIQUE (citing_doc_id, cited_doc_id, relationship_type)
);

-- 3. Chunk Storage & Vector Embeddings
CREATE TABLE IF NOT EXISTS legal_chunks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    document_id UUID NOT NULL REFERENCES legal_documents(id) ON DELETE CASCADE,
    chunk_index INT NOT NULL,
    chunk_text TEXT NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb, -- { "act": "...", "section": "...", "chapter": "...", "bench": "...", "structure_type": "..." }
    tsv_content TSVECTOR GENERATED ALWAYS AS (to_tsvector('english', chunk_text)) STORED,
    is_good_law BOOLEAN DEFAULT TRUE, -- Granular per-chunk validity for partial overruling
    embedding VECTOR(768), -- Optimized for Google text-embedding-004 (768 dimensions)
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 4. High-Performance Indices
CREATE INDEX IF NOT EXISTS idx_chunks_embedding_hnsw ON legal_chunks USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);
CREATE INDEX IF NOT EXISTS idx_chunks_tsv ON legal_chunks USING GIN (tsv_content);
CREATE INDEX IF NOT EXISTS idx_chunks_metadata ON legal_chunks USING GIN (metadata);
CREATE INDEX IF NOT EXISTS idx_chunks_good_law ON legal_chunks (is_good_law);
CREATE INDEX IF NOT EXISTS idx_chunks_doc_id ON legal_chunks (document_id);
CREATE INDEX IF NOT EXISTS idx_documents_good_law ON legal_documents (is_good_law);
CREATE INDEX IF NOT EXISTS idx_documents_active_statute ON legal_documents (is_active_statute);
CREATE INDEX IF NOT EXISTS idx_documents_doc_type ON legal_documents (doc_type);
CREATE INDEX IF NOT EXISTS idx_precedent_citing ON precedent_graph (citing_doc_id);
CREATE INDEX IF NOT EXISTS idx_precedent_cited ON precedent_graph (cited_doc_id);
