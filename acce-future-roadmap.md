# 🚀 ACCE Future Roadmap

This document contains post-MVP enhancements and advanced features that are not part of the initial MVP scope. These features will be implemented in subsequent phases based on user feedback and system maturity.

---

## 📥 Future: Advanced Topic Input Layer

### 3-Agent Topic Input Architecture

For MVP, we use a single **Topic Intake** agent. In future phases, this can be split into three specialized agents for better control and flexibility.

#### 1a. Topic Parser (Future)

**Purpose:** Cleans and enriches user-provided seed topics.

**Functions:**
- **Cleaning**: Removes ambiguity, normalizes phrasing, expands abbreviations
- **Expansion**: Generates topic variants and related concepts
- **Context Addition**: 
  - **Jurisdiction**: Geographic/legal context (e.g., "US tax law" vs "UK tax law")
  - **Trend**: Temporal context (e.g., "2024 tax changes")
  - **Intent**: Content goal (e.g., "explain", "compare", "debunk")
- **Keyword Extraction**: Identifies key terms for search/discovery

**Output (`parsed_topic.json`):**
```json
{
  "original": "tax deductions",
  "cleaned": "tax deductions",
  "variants": [
    "tax deductions for individuals",
    "tax deduction strategies",
    "itemized vs standard deductions"
  ],
  "keywords": ["tax", "deductions", "IRS", "itemized", "standard"],
  "context": {
    "jurisdiction": "US",
    "trend": "2024 tax season",
    "intent": "explain"
  },
  "expanded_query": "US tax deductions 2024 explanation guide"
}
```

#### 1b. Topic Discovery Agent (Future)

**Purpose:** Finds emerging and relevant topics from external sources.

**Functions:**
- **API Integration**: Queries YouTube Trends, Reddit, Google Trends, Twitter/X, news APIs
- **Scoring Algorithm**: Ranks topics by:
  - **Relevance**: Match to creator's niche and parsed topic
  - **Novelty**: How new/untapped the topic is
  - **Interest Velocity**: Rate of growing interest (trending up/down)
  - **Competition**: How many creators have covered it recently
- **Deduplication**: Removes topics already covered by creator

**Output (`ranked_topics.json`):**
```json
{
  "topics": [
    {
      "topic": "New 2024 tax deduction for remote workers",
      "scores": {
        "relevance": 0.92,
        "novelty": 0.85,
        "interest_velocity": 0.78,
        "competition": 0.3,
        "overall": 0.86
      },
      "sources": ["YouTube Trends", "Reddit r/tax"],
      "trend_data": {
        "search_volume_7d": 15000,
        "growth_rate": "+45%"
      }
    }
  ],
  "discovered_at": "timestamp"
}
```

#### 1c. Topic Selector (Future)

**Purpose:** Final topic selection with user control.

**Functions:**
- **Auto-Selection**: If configured, picks top N topics automatically
- **User Approval Mode**: Presents ranked list, waits for creator selection
- **Multi-Topic Support**: Can queue multiple topics for batch processing
- **Topic Validation**: Ensures selected topic hasn't been covered recently

**When to Implement:**
- When discovery becomes more sophisticated
- When multi-topic workflows are needed
- When complex parsing logic is required

---

## 🔬 Future: Advanced Research Module

### 3-Agent Research Architecture

For MVP, we use **Research Collector** + **Research Synthesizer** (2 agents). In future phases, the Synthesizer can be split into two agents for more sophisticated processing.

#### 2b. Insight Summarizer (Future Split)

**Purpose:** Extracts and structures key information from raw research.

**Functions:**
- **Fact Extraction**: Pulls out key facts, statistics, dates, numbers
- **Quote Extraction**: Identifies quotable statements from experts/sources
- **Example Identification**: Finds concrete examples and case studies
- **Deduplication**: Removes duplicate facts across sources, keeps best source
- **Source Metadata**: Links each insight to its source(s) with confidence scores
- **Data Structuring**: Organizes insights by type (facts, quotes, examples, data)

**When to Split from Synthesizer:**
- When semantic similarity deduplication is needed (beyond exact match)
- When separate fact/quote/example extraction pipelines are required
- When advanced insight categorization is needed

#### 2c. Cluster Synthesizer (Future Split)

**Purpose:** Groups insights into coherent themes and talking points.

**Functions:**
- **Thematic Clustering**: Groups related insights using semantic similarity
- **Talking Point Formation**: Creates narrative-ready talking points from clusters
- **Logical Flow**: Orders clusters/talking points for natural narrative progression
- **Gap Identification**: Flags areas where more research might be needed

**When to Split from Synthesizer:**
- When multi-pass clustering is needed
- When advanced thematic analysis is required
- When gap identification becomes sophisticated

---

## 📝 Future: Expandable Bullets Feature

**Status:** Post-MVP enhancement

**Description:** Bullets with expandable details on demand - flexible format where creators get bullets for speed but can expand sections for detailed explanations.

**Configuration:**
```json
{
  "script_format": {
    "default": "expandable",
    "expandable": {
      "enabled": true,
      "default_collapsed": true,
      "expand_on_hover": false
    }
  }
}
```

**Implementation:**
- Uses HTML `<details>` tags or markdown extensions
- Requires UI support for collapsible sections
- Adds rendering complexity

**When to Implement:**
- After MVP validates core script generation
- When UI framework supports expandable sections
- When creators request this feature

---

## 📱 Future: Short-Form Content Generation

**Status:** Post-MVP enhancement (optional in MVP)

The `Short-Form Adapter` generates platform-specific derivative content from the main video script and/or blog post.

**Supported Formats:**

| Platform | Output Type | Character Limit | Use Case |
|----------|-------------|-----------------|----------|
| **Twitter/X** | Thread (3-5 tweets) | 280 chars/tweet | Teaser thread with key insights |
| **LinkedIn** | Post (single or carousel) | 3000 chars | Professional summary with hook |
| **Instagram** | Caption + hashtags | 2200 chars | Visual-first summary |
| **TikTok** | Video description | 2200 chars | Hook-focused description |
| **Reddit** | Post (r/explainlikeimfive style) | Platform-specific | Community engagement |
| **Newsletter** | Email snippet | Flexible | Email campaign teaser |

**Generation Strategy:**
- Can generate from script only, blog only, or both
- Platform-specific tone adjustments
- Includes hashtags and CTAs

**When to Implement:**
- After MVP core pipeline is stable
- When creators request multi-platform content
- When short-form performance tracking is needed

---

## 🧠 Future: Vector DB & Voice Memory Architecture

**Status:** Post-MVP enhancement

**Current MVP Approach:** Learn tone from edits only (no embeddings)

**Future Enhancement:** Vector embeddings for voice memory

### Voice Memory Embeddings

**Purpose:** Preserve creator's phrasing and rhythm using semantic similarity.

**Implementation:**
- Store embeddings of creator's past scripts in vector DB
- Agents retrieve similar passages before generating
- Match style using semantic similarity (not just pattern matching)

**Storage Options:**
- **pgvector** (Postgres extension) - single database solution
- **Separate Vector DB** (Qdrant, Chroma) - specialized performance
- **Supabase/Pinecone** - managed vector services

**When to Implement:**
- When edit-based learning reaches limits
- When creators want more sophisticated voice matching
- When historical corpus becomes large (>100 scripts)

### Historical Corpus Indexing

**Purpose:** Indexed library of all past projects for semantic search.

**Functions:**
- Embed all past projects in vector DB
- Enable semantic search across content history
- Find similar topics/approaches from past work

**When to Implement:**
- When corpus size makes linear search slow
- When cross-project learning is needed
- When topic similarity matching is required

---

## 🔄 Future: Advanced Learning Features

### A/B Testing Framework

**Purpose:** Generate 2-3 variations of key elements (hook, structure) and track which performs better.

**Implementation:**
- Generate multiple variations
- Track performance metrics per variation
- Update heuristics based on winners
- Enable rollback if needed

**When to Implement:**
- After MVP learning loop is stable
- When enough performance data exists
- When systematic experimentation is needed

### Advanced Deduplication

**Purpose:** Semantic similarity-based deduplication (beyond exact match).

**Implementation:**
- Use embeddings to find semantically similar facts
- Merge similar insights intelligently
- Reduce redundancy in research notes

**When to Implement:**
- When exact-match deduplication misses duplicates
- When research volume increases
- When semantic similarity tools are integrated

### Advanced Learning Velocity Control

**Purpose:** Sophisticated update mechanisms with confidence thresholds.

**Implementation:**
- Multi-signal learning (edits + performance + A/B tests)
- Confidence-weighted updates
- Automated rollback on regression
- Learning rate adaptation

**When to Implement:**
- When learning loop needs fine-tuning
- When multiple signal sources exist
- When automated optimization is needed

---

## 🔌 Future: Advanced Orchestration

### Workflow Graph (LangGraph / CrewAI)

**Status:** Post-MVP enhancement

**Purpose:** Event-driven DAG with hand-offs and retries.

**Benefits:**
- Better error handling and retries
- Parallel execution where possible
- State persistence across restarts
- Visual workflow debugging

**When to Implement:**
- When sequential script becomes limiting
- When multi-user support is needed
- When complex workflows emerge

### Async Queue System (Temporal / BullMQ)

**Status:** Enterprise phase

**Purpose:** Background jobs, scalable multi-user support.

**Benefits:**
- High-volume processing
- Distributed execution
- Job scheduling and prioritization
- Enterprise-grade reliability

**When to Implement:**
- When scaling to many creators
- When background processing is needed
- When enterprise features are required

---

## 🛡️ Future: Advanced Resilience

### Multi-Provider Fallback

**Status:** Post-MVP enhancement

**Purpose:** Support multiple LLM providers with automatic failover.

**Implementation:**
- OpenAI (GPT-4, GPT-3.5)
- Anthropic (Claude)
- Local models (Ollama, vLLM)
- Automatic provider switching on failure

**When to Implement:**
- When API reliability becomes critical
- When cost optimization is needed
- When provider diversity is required

### Advanced Caching Strategy

**Purpose:** Multi-level caching with semantic similarity.

**Implementation:**
- Cache by topic hash
- Cache by research hash
- Cache by outline hash
- Semantic similarity for cache hits

**When to Implement:**
- When API costs become significant
- When similar topics recur frequently
- When cache hit rates can be improved

---

## 📊 Future: Advanced Monitoring

### Comprehensive Monitoring Dashboard

**Purpose:** Real-time visibility into system health and learning progress.

**Features:**
- Pipeline health metrics
- Agent performance tracking
- Learning effectiveness visualization
- Cost and token usage analytics
- A/B test results dashboard

**When to Implement:**
- When system complexity increases
- When operational visibility is needed
- When debugging becomes difficult

---

## 🎯 Implementation Phases

### Phase 2 (Post-MVP)
1. Short-form content generation
2. Advanced research module (3 agents)
3. Workflow graph orchestration
4. Multi-provider fallback
5. Advanced caching

### Phase 3 (Scale)
1. Vector DB and voice memory
2. A/B testing framework
3. Advanced deduplication
4. Comprehensive monitoring
5. Async queue system

### Phase 4 (Enterprise)
1. Multi-tenant optimizations
2. Advanced learning velocity control
3. Enterprise-grade reliability
4. Advanced analytics and reporting

---

## 📝 Notes

- All features in this roadmap are **optional** and will be prioritized based on:
  - User feedback from MVP
  - System performance and bottlenecks
  - Business requirements
  - Technical feasibility

- MVP focuses on **core value**: Fast, accurate research and script generation with basic learning from edits.

- Future enhancements should be validated against actual user needs before implementation.

