
# ⚙️ Part 2 — System Architecture Overview

The **Agentic Content Creation Engine (ACCE)** is organized into **three cooperating layers**:

1. **Context & Memory Layer** – stores creator profiles, tone, and learning data.  
2. **Production Layer** – executes the content pipeline (topic → research → script → blog).  
3. **Learning & Optimization Layer** – analyzes performance and adapts future outputs.

Each layer communicates through structured JSON objects and Postgres database.

---

## 🧩 1. High-Level Architecture

```
       ┌───────────────────────────────┐
       │       Context & Memory        │
       │  (creator profiles, history)  │
       └──────────────┬────────────────┘
                      │
         ┌────────────┴────────────┐
         │                         │
         ▼                         ▼
       ┌───────────────────────────────┐
       │        Production Layer        │
       │ topic → research → framing →   │
       │ outline → script → visuals →   │
       │ blog                           │
       └──────────────┬────────────────┘
                      │
                      ▼
       ┌───────────────────────────────┐
       │   Learning & Optimization      │
       │  (evaluation → improvement)    │
       └──────────────┬────────────────┘
                      │
                      │ (feedback loop)
                      └──────────────────┐
                                         │
                                         ▼
                            [Updates Memory Layer]
```

**Communication Pattern (MVP):**
- **Production → Memory**: Read-only queries for context (creator profile from Postgres, learned preferences)
- **Production → Learning**: Sends completed projects and performance data
- **Learning → Memory**: Writes updated creator profile (learned from edits), prompt templates, and insights
- **Memory → Production**: Provides personalized context for each generation (from Postgres)

All three layers exchange data via a **shared content object** (`content_project.json`).

---

## 🧠 2. Context & Memory Layer (MVP)

This layer provides *continuity and personalization* across all generations.

| Component | Purpose | Key Data |
|------------|----------|----------|
| **Creator Profile** | Defines tone, pacing, structure, goals, and audience. Learned from edits. | Postgres `creators.profile_json` |
| **Edit Patterns** | Learned preferences from script edits (phrases to avoid/add). | Postgres `script_edits` table + analysis |
| **Performance Metrics** | Engagement metrics: CTR, watch time, retention. | Postgres `performance_metrics` table |
| **Historical Projects** | Past projects for reference and learning. | Postgres `projects` table + file system |
| **System Settings** | Constraints such as max video length, preferred format. | Postgres or JSON config |

**MVP Simplifications:**
- No vector embeddings (learn from edits only)
- No semantic similarity search (simple pattern matching)
- Edit-based learning (not embedding-based)

All production agents query this layer (Postgres) before generating new content.

---

## ⚙️ 3. Production Layer (MVP)

The **production pipeline** transforms an idea into a publish-ready output. This is the simplified MVP architecture.

| Stage | Agent | Function | Input | Output | Execution Mode |
|-------|--------|-----------|--------|---------|----------------|
| **1** | `Topic Intake` | Parses user topic, validates, handles selection. Can trigger optional discovery. | User input | `selected_topic.json` | Synchronous |
| **2a** | `Research Collector` | Uses web search + RAG to collect news, blogs, papers, laws, etc. | Selected topic | `raw_research.json` | Synchronous (5-10 min) |
| **2b** | `Research Synthesizer` | Summarizes insights, removes duplicates, groups into themes/talking points. | Raw research | `research_notes.md` | Synchronous |
| **3** | `Framing Agent` | Suggests creative angles and emotional hooks. | Research notes | `frames.json` | Synchronous |
| **4** | `Outline Agent` | Builds narrative structure aligned with creator style. | Chosen frame | `outline.md` | Synchronous |
| **5** | `Script Generator` | Expands outline into script format (full/bullets/mixed) per creator preference. | Outline + format config | `script_draft.md` | Synchronous (longest stage) |
| **6** | `Script Refiner` | Improves clarity, pacing, transitions, and facts. | Script draft | `script_final.md` | Synchronous |
| **7** | `Visual Planner` | Recommends b-roll, text, charts, or timing cues. | Final script | `visual_plan.json` | Synchronous |
| **8** | `Blog Adapter` | Converts script to SEO-friendly article. | Final script | `blog_post.md` | Synchronous |

**Notes:**
- **MVP Simplification**: Topic Intake combines parsing + selection (future: can split to 3 agents)
- **MVP Simplification**: Research Synthesizer combines summarization + deduplication + clustering (future: can split to 3 agents)
- Stages 7 and 8 can run in parallel since they both depend only on the final script.
- **Short-form content is post-MVP** (see `acce-future-roadmap.md`)

### Output Directory Structure (MVP)

```
/projects/<project_id>/
├── project_metadata.json  # lightweight, full data in Postgres
├── selected_topic.json
├── raw_research.json
├── research_notes.md
├── frames.json
├── outline.md
├── script_draft_v1.md
├── script_draft_v2.md  # if edited
├── script_final_v1.md
├── script_final_v2.md  # if edited
├── visual_plan.json
└── blog_post.md
```

Each file is versioned and linked to its corresponding project in Postgres for traceability.

**Note:** For detailed breakdowns of 3-agent architectures, see `acce-future-roadmap.md`.

---

### 📝 Script Format Flexibility (MVP)

**Problem:** Different creators prefer different script formats - some want full scripts, others want bullets, and some want a mix.

**Solution:** Configurable script format (MVP supports full, bullets, and mixed).

**Format Options:**

| Format | Description | Use Case |
|--------|-------------|----------|
| **Full Script** | Complete conversational script for every section | Creators who read verbatim |
| **Bullet Points** | Key points only, creator improvises | Experienced creators, faster production |
| **Mixed** | Full script for hook/intro/CTA, bullets for middle | Balanced approach |

**Configuration (stored in Postgres `creators.profile_json`):**
```json
{
  "script_format": {
    "default": "mixed",  // "full" | "bullets" | "mixed"
    "full_sections": ["hook", "intro", "cta"],  // for "mixed" format
    "bullet_sections": ["main_points", "examples"]
  }
}
```

**Script Output Example (Mixed Format):**
```markdown
# Video Script: New 2024 Tax Deduction for Remote Workers

## Hook (Full Script)
Hey everyone, if you've been working from home, the IRS just made your life a lot easier. There's a new tax deduction that could save you up to $1,500, and it's way simpler than the old home office deduction. Let me break down exactly how it works.

## Intro (Full Script)
I'm [Creator Name], and today we're diving into the new 2024 remote worker tax deduction. This is a game-changer for millions of people, and I want to make sure you don't miss out.

## Main Points (Bullets)
- **Eligibility Requirements**
  - Work from home 50%+ of time
  - Dedicated workspace required
  - Must be 1099/self-employed (not W-2)
  
- **How Much You Can Deduct**
  - Maximum: $1,500
  - Based on days worked from home
  - Flat rate (no square footage calculation)
  
- **How to Claim**
  - Use Form 8829 (simplified version)
  - Attach to Schedule C
  - Keep receipts for home office expenses

## CTA (Full Script)
If this applies to you, make sure to bookmark this video and set a reminder for tax season. And if you found this helpful, hit that subscribe button - I've got more tax tips coming your way.
```

**Implementation:**
- Script Generator reads format config from creator profile in Postgres
- Generates appropriate format per section
- Refiner maintains format consistency

**Note:** Expandable bullets feature is post-MVP (see `acce-future-roadmap.md`)

---

## 📈 4. Learning & Optimization Layer (MVP)

This layer converts creator feedback and audience analytics into model improvements.

| Module | Description | Output |
|---------|--------------|---------|
| **Performance Collector** | Ingests engagement data (CTR, watch time, likes) via YouTube API v3 + manual fallback | Postgres `performance_metrics` table |
| **Edit Tracker** | Captures script edits via file versioning, computes diffs | Postgres `script_edits` table |
| **Pattern Analyzer** | Analyzes edit patterns and performance correlations | Edit pattern insights |
| **Prompt Optimizer** | Adjusts generation prompts based on edit patterns | Updated prompt templates in Postgres |
| **Learning Log Manager** | Maintains chronological record of improvements | Postgres `learning_log` table |

**MVP Simplifications:**
- No vector embeddings (learn from edits only)
- No A/B testing framework (post-MVP)
- Weekly batch processing (not real-time)
- Simple pattern matching on edits (not semantic similarity)

---

## 🔄 4a. MVP Learning Loop (Concrete Implementation)

### Performance Collection

**Primary Method: YouTube Data API v3 (Analytics)**

**Metrics Collected:**
- **CTR** (Click-Through Rate): Percentage of impressions that resulted in views
- **Average Watch Time**: Mean watch duration in seconds
- **Retention Curve**: Array of retention percentages at key intervals (0:00, 0:15, 0:30, 1:00, etc.)
- **Likes/Dislikes**: Engagement counts
- **Views**: Total view count

**Collection Process:**
1. Creator publishes video and provides YouTube video ID
2. System stores video ID in `projects` table
3. Daily polling job queries YouTube Analytics API for metrics
4. Metrics stored in `performance_metrics` table
5. Collection continues for 30 days post-publish (configurable)

**Manual Fallback:**
- If YouTube API unavailable or creator doesn't have API access
- Creator can manually input metrics via a lightweight web form (or CLI prompt) that captures CTR, average watch time, retention checkpoints, likes/dislikes, and total views
- Inputs stored with `source = 'manual'` flag and include `submitted_by` + `submitted_at` metadata for auditing
- Same data structure as API-collected metrics to keep downstream learning logic unchanged

**API Implementation:**
```python
# YouTube Data API v3 integration
def collect_performance_metrics(video_id, project_id):
    try:
        # Query YouTube Analytics API
        metrics = youtube_api.get_video_analytics(
            video_id,
            metrics=['ctr', 'averageViewDuration', 'likes', 'dislikes', 'views']
        )
        
        # Get retention curve
        retention = youtube_api.get_retention_curve(video_id)
        
        # Store in Postgres
        store_metrics(project_id, video_id, metrics, retention, source='youtube_api')
    except APIError:
        # Fallback: mark for manual input
        mark_for_manual_input(project_id, video_id)
```

### Edit Capture

**Method: File Versioning System**

**Process:**
1. When creator edits script, system saves new version (e.g., `script_draft_v2.md`)
2. System computes diff between versions using `difflib` or similar
3. Diff analysis identifies:
   - **Additions**: New text added
   - **Deletions**: Text removed
   - **Modifications**: Text changed
4. Each edit tracked with:
   - Section context (hook, intro, main_points, cta)
   - Edit type (addition/deletion/modification)
   - Timestamp
   - Diff data (JSONB in Postgres)

**Edit Tracking Schema:**
```sql
CREATE TABLE script_edits (
  id UUID PRIMARY KEY,
  project_id UUID REFERENCES projects(id),
  stage TEXT,  -- 'script_draft' or 'script_final'
  version_number INTEGER,
  file_path TEXT,
  edit_type TEXT,  -- 'addition', 'deletion', 'modification'
  section TEXT,  -- 'hook', 'intro', 'main_points', 'cta'
  diff_json JSONB,  -- structured diff data
  created_at TIMESTAMP
);
```

**Diff Analysis Example:**
```python
def track_script_edit(project_id, old_version_path, new_version_path):
    old_content = read_file(old_version_path)
    new_content = read_file(new_version_path)
    
    # Compute diff
    diff = compute_diff(old_content, new_content)
    
    # Identify sections and edit types
    edits = analyze_diff_by_section(diff)
    
    # Store each edit
    for edit in edits:
        store_edit(project_id, edit)
```

### Learning Signals

**Edit Pattern Analysis:**
- **Edit Frequency by Section**: Track which sections get edited most (hook, intro, main_points, cta)
- **Common Edit Patterns**: 
  - Phrases frequently removed (e.g., "In conclusion..." removed 80% of time)
  - Structures frequently changed (e.g., bullet points converted to paragraphs)
  - Additions (e.g., creator always adds personal anecdotes)
- **Performance Correlation**: 
  - Which edit patterns correlate with better CTR?
  - Which script structures lead to higher watch time?
  - Which hooks perform best?

**Pattern Analysis Example:**
```python
def analyze_edit_patterns(creator_id, last_30_days=True):
    edits = get_edits(creator_id, last_30_days)
    
    patterns = {
        "frequently_removed_phrases": find_removed_phrases(edits),
        "frequently_added_phrases": find_added_phrases(edits),
        "section_edit_frequency": count_edits_by_section(edits),
        "structure_changes": find_structure_changes(edits)
    }
    
    return patterns
```

### Update Mechanism

**Weekly Batch Processing:**

1. **Every Sunday** (configurable), system runs learning batch job:
   - Analyzes all edits from past week
   - Analyzes performance metrics from published videos
   - Identifies patterns and correlations

2. **Pattern-Based Updates:**
   - If creator removes phrase X in 80%+ of scripts → add to "avoid_phrases" in creator profile
   - If creator adds phrase Y frequently → add to "common_phrases" in creator profile
   - If structure Z correlates with better performance → update prompt templates

3. **Prompt Template Updates:**
   - Update system prompts based on edit patterns
   - Store updated prompts in `learning_log` table
   - Track which changes improved outcomes

4. **Creator Profile Updates:**
   - Update `creators.profile_json` with learned preferences
   - Update script format preferences if patterns detected
   - Update tone preferences based on edits

**Learning Velocity:**
- **Fast Learning**: Human edits (immediate style guide updates in profile)
- **Medium Learning**: Performance patterns (weekly prompt adjustments)
- **Slow Learning**: Long-term trends (monthly heuristic updates)

---

## ✅ 4b. MVP Completion Criteria

The MVP is considered "complete" when all of the following criteria are met:

### 1. Functional Requirements

- ✅ System can generate publish-ready scripts from topic input
- ✅ All 8 pipeline stages working end-to-end (Topic Intake → Blog Adapter)
- ✅ Creator can edit scripts and system tracks changes
- ✅ System can collect performance metrics (YouTube API + manual fallback)
- ✅ Learning loop processes edits and updates prompts

### 2. Data Requirements

- ✅ **At least 5 published videos** with performance data collected
  - Metrics must include CTR, watch time, and retention curve
  - Can be mix of API-collected and manual input
- ✅ **At least 20 script edits** tracked across projects
  - Edits must span multiple projects (not all from one project)
  - Must include different edit types (additions, deletions, modifications)

### 3. Learning Requirements

**At least ONE of the following must be demonstrated:**

- ✅ **Edit Frequency Decreases**: System learns creator preferences
  - Edit frequency decreases over time (e.g., 5 edits per script → 2 edits per script)
  - OR creator reports scripts require less editing
  
- ✅ **Performance Metrics Improve**: System learns what works
  - CTR trending up over time
  - OR average watch time increasing
  - OR retention curve improving
  
- ✅ **Time Savings Achieved**: Core value proposition met
  - Creator reports spending <15% of original research/writing time
  - OR creator can produce 1-2 scripts per week (vs. previous rate)

### 4. Quality Requirements

- ✅ Scripts pass basic quality gates:
  - Format validation (JSON schema, markdown structure)
  - Content quality checks (non-empty, reasonable length)
  - Fact-checking for critical topics (legal/financial/medical)
- ✅ No critical bugs blocking production use
- ✅ System can handle errors gracefully (retry failed stages, checkpoint recovery)

### 5. Operational Requirements

- ✅ Postgres database schema implemented and tested
- ✅ File versioning system working for edit tracking
- ✅ YouTube API integration working (or manual fallback functional)
- ✅ Weekly learning batch job running successfully
- ✅ Basic logging and error tracking in place

**MVP Completion Checklist:**
- [ ] 5+ published videos with metrics
- [ ] 20+ script edits tracked
- [ ] Learning improvement demonstrated (edit frequency OR performance OR time savings)
- [ ] All quality gates passing
- [ ] No critical bugs
- [ ] All operational systems functional

---

## ⚙️ 4c. Orchestration (MVP)

### Pattern: Sequential Python Script

**Implementation:**
- Single Python process executing agents in order
- State stored in Postgres (project status, stage outputs)
- File artifacts in JSON/Markdown in `/projects/<project_id>/`
- Error handling: Retry failed stages, checkpoint after each stage

**Orchestration Flow:**
```python
def run_pipeline(project_id):
    project = get_project(project_id)
    
    try:
        # Stage 1: Topic Intake
        update_status(project_id, 'topic_intake')
        topic = topic_intake_agent(project.topic)
        save_output(project_id, 'topic_intake', topic)
        
        # Stage 2a: Research Collector
        update_status(project_id, 'research_collecting')
        raw_research = research_collector_agent(topic)
        save_output(project_id, 'research_collector', raw_research)
        
        # Stage 2b: Research Synthesizer
        update_status(project_id, 'research_synthesizing')
        research_notes = research_synthesizer_agent(raw_research)
        save_output(project_id, 'research_synthesizer', research_notes)
        
        # Stage 3: Framing
        update_status(project_id, 'framing')
        frames = framing_agent(research_notes)
        save_output(project_id, 'framing', frames)
        
        # ... continue for all 8 stages
        
        update_status(project_id, 'complete')
    except Exception as e:
        handle_error(project_id, e)
        # Can resume from last successful stage
```

**Error Handling:**
- Each stage checkpoints its output to Postgres
- On failure, system can resume from last successful stage
- Retry logic: Exponential backoff, max 3 attempts per stage
- Failed stages logged for debugging

**State Management:**
- Project status stored in Postgres `projects.status` column
- Stage outputs stored in Postgres `projects.outputs` JSONB column
- File paths stored in Postgres, actual files in filesystem

**No Workflow Engine Needed for MVP:**
- LangGraph/CrewAI can be added post-MVP
- Sequential script is sufficient for single-user MVP
- Can upgrade to workflow graph when multi-user support needed

---

## 👤 4d. Creator Onboarding (MVP)

### No Voice/Style Onboarding in MVP

**Approach:** System learns creator preferences from edits only.

### Onboarding Flow

1. **Creator Signs Up**
   - Provides basic info: name, niche, channel URL
   - System creates creator profile in Postgres

2. **Initial Profile Creation**
   ```sql
   INSERT INTO creators (id, name, niche, channel_url, profile_json, created_at)
   VALUES (
     gen_random_uuid(),
     'Creator Name',
     'Finance',
     'https://youtube.com/@creator',
     '{"script_format": {"default": "mixed"}}'::jsonb,
     NOW()
   );
   ```

3. **First Project**
   - Creator provides first topic
   - System generates first script using default prompts/tone
   - Creator edits script → system tracks edits

4. **Learning Begins**
   - System analyzes first edits
   - Updates creator profile with learned preferences
   - Next script reflects learned preferences

5. **Iterative Improvement**
   - Each project improves system understanding
   - Edit patterns become clearer over time
   - Performance data (when available) refines learning

### Learning Approach

**Start with Defaults:**
- Default prompts for all agents
- Default tone (conversational, accessible)
- Default script format (mixed: full hook/intro/CTA, bullets for middle)

**Learn from Edits:**
- Track which phrases creator removes → add to "avoid_phrases"
- Track which phrases creator adds → add to "common_phrases"
- Track structure changes → update format preferences
- Track section edit frequency → adjust generation focus

**Update Creator Profile:**
```json
{
  "script_format": {
    "default": "mixed",
    "full_sections": ["hook", "intro", "cta"],
    "bullet_sections": ["main_points"]
  },
  "tone_preferences": {
    "learned_from_edits": true,
    "avoid_phrases": ["In conclusion", "As we can see"],
    "common_phrases": ["Let me break this down", "Here's the thing"]
  },
  "updated_at": "2024-01-15T10:30:00Z"
}
```

**No Embeddings, No Vector Search:**
- Simple pattern matching on edits
- String matching for phrases
- Frequency analysis for preferences
- Performance correlation for optimization

**Benefits:**
- No upfront work for creator
- System adapts to creator naturally
- Learning happens organically
- No complex onboarding process

---

## 🧱 5. Data Model Summary (MVP)

| Object | Description | Stored As |
|---------|--------------|-----------|
| **Creator Profile** | Configuration for each creator. | Postgres `creators` table (JSONB) |
| **Content Project** | Active work unit connecting all agents. | Postgres `projects` table + JSON files |
| **Performance Metrics** | Metrics per published video. | Postgres `performance_metrics` table |
| **Script Edits** | Edit tracking for learning. | Postgres `script_edits` table |
| **Learning Log** | Cumulative improvements. | Postgres `learning_log` table |

### Postgres Schema (MVP)

```sql
-- Creators table
CREATE TABLE creators (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  niche TEXT,
  channel_url TEXT,
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW(),
  profile_json JSONB DEFAULT '{"script_format": {"default": "mixed"}}'::jsonb
);

-- Projects table
CREATE TABLE projects (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  creator_id UUID NOT NULL REFERENCES creators(id),
  topic TEXT NOT NULL,
  status TEXT NOT NULL,  -- 'topic_intake', 'research_collecting', 'research_synthesizing', 'framing', 'outline', 'scripting', 'refining', 'visuals', 'blog', 'complete'
  verification_level TEXT,  -- 'critical', 'high', 'medium', 'low'
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW(),
  completed_at TIMESTAMP,
  project_json JSONB DEFAULT '{}'::jsonb,  -- lightweight metadata
  outputs JSONB DEFAULT '{}'::jsonb  -- stage output paths and timestamps
);

-- Performance metrics table
CREATE TABLE performance_metrics (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id UUID NOT NULL REFERENCES projects(id),
  video_id TEXT,  -- YouTube video ID
  ctr DECIMAL,
  avg_watch_time INTEGER,  -- seconds
  retention_curve JSONB,  -- array of retention percentages
  likes INTEGER,
  dislikes INTEGER,
  views INTEGER,
  collected_at TIMESTAMP DEFAULT NOW(),
  source TEXT NOT NULL  -- 'youtube_api' or 'manual'
);

-- Edit tracking table
CREATE TABLE script_edits (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id UUID NOT NULL REFERENCES projects(id),
  stage TEXT NOT NULL,  -- 'script_draft' or 'script_final'
  version_number INTEGER NOT NULL,
  file_path TEXT NOT NULL,
  edit_type TEXT NOT NULL,  -- 'addition', 'deletion', 'modification'
  section TEXT,  -- 'hook', 'intro', 'main_points', 'cta'
  diff_json JSONB,  -- structured diff data
  created_at TIMESTAMP DEFAULT NOW()
);

-- Learning log table
CREATE TABLE learning_log (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  creator_id UUID NOT NULL REFERENCES creators(id),
  change_type TEXT NOT NULL,  -- 'prompt_update', 'style_preference', etc.
  change_data JSONB NOT NULL,
  triggered_by TEXT NOT NULL,  -- 'edit_pattern', 'performance', etc.
  created_at TIMESTAMP DEFAULT NOW()
);

-- Indexes for performance
CREATE INDEX idx_projects_creator_id ON projects(creator_id);
CREATE INDEX idx_projects_status ON projects(status);
CREATE INDEX idx_performance_metrics_project_id ON performance_metrics(project_id);
CREATE INDEX idx_script_edits_project_id ON script_edits(project_id);
CREATE INDEX idx_script_edits_created_at ON script_edits(created_at);
CREATE INDEX idx_learning_log_creator_id ON learning_log(creator_id);
```

### File Structure

```
/projects/<project_id>/
├── project_metadata.json  # lightweight, full data in Postgres
├── selected_topic.json
├── raw_research.json
├── research_notes.md
├── frames.json
├── outline.md
├── script_draft_v1.md
├── script_draft_v2.md  # if edited
├── script_final_v1.md
├── script_final_v2.md  # if edited
├── visual_plan.json
└── blog_post.md
```

---

## 🔌 6. Orchestration (MVP)

**MVP Choice: Sequential Python Script**

See Section 4c for detailed orchestration implementation.

**Post-MVP Options:**
- **Workflow Graph (LangGraph / CrewAI)**: Event-driven DAG with hand-offs and retries (see `acce-future-roadmap.md`)
- **Async Queue System (Temporal / BullMQ)**: Background jobs, scalable multi-user support (see `acce-future-roadmap.md`)

**LLM Provider Abstraction (MVP):**
All agents use a unified LLM interface that supports:
- OpenAI (GPT-4, GPT-3.5) - primary
- Anthropic (Claude) - fallback
- Simple retry logic with exponential backoff

**Note:** Multi-provider fallback complexity is post-MVP (see `acce-future-roadmap.md`)

---

## 🧠 7. Memory Architecture (MVP)

**MVP Storage Stack:** Postgres + JSON files only

| Layer | Tool | Function |
|--------|------|----------|
| **Project State** | Postgres | Active project status, metadata, stage outputs |
| **Creator Profiles** | Postgres | Creator configuration, script format preferences, verification levels |
| **Performance Metrics** | Postgres | Engagement data (CTR, watch time, retention) |
| **Learning Log** | Postgres | Edit patterns, prompt updates, style preferences |
| **Project Artifacts** | JSON/Markdown files | Research notes, scripts, outlines, visual plans |

**Why This Stack:**
- **Single Database**: Postgres handles all structured data (no Redis, no DuckDB)
- **File System**: JSON/Markdown files for project artifacts (simple, versionable)
- **No Vector DB**: Voice memory/embeddings removed from MVP (learn from edits only)
- **Simplified Ops**: One database to manage, one file system to backup

**Storage Details:**
- **Postgres**: All relational data, JSONB for flexible configs
- **File System**: `/projects/<project_id>/` directory per project
- **Versioning**: File versioning for scripts (script_draft_v1.md, script_draft_v2.md)
- **No Caching Layer**: Postgres handles active project state directly

Agents read from Postgres before generation and write back updates after each stage.

---

## 🔁 8. End-to-End Flow Summary (MVP)

```

[Creator Profile] + [Settings]
↓
Topic Intake
↓
Research Collector → Research Synthesizer
↓
Framing
↓
Outline
↓
Script Generation (format: full/bullets/mixed)
↓
Refinement
↓
Visuals + Blog Adaptation
↓
Publishing & Performance Data
↓
Learning Feedback (from edits + metrics)
↺

```

This closed loop is what makes ACCE **agentic**: it doesn't just automate; it learns, adapts, and continually improves.

**MVP Simplifications:**
- Single Topic Intake agent (not 3 separate agents)
- Research Synthesizer combines summarization + clustering (not 3 separate agents)
- No short-form content generation (post-MVP)
- Learning from edits only (no vector embeddings)

---

## 🔄 9. Agent Communication & State Management

### Communication Patterns

| Pattern | Use Case | Implementation |
|---------|----------|----------------|
| **Sequential Handoff** | Production pipeline stages | Each agent reads `content_project.json`, adds output, passes to next |
| **Event-Driven** | Learning layer updates | Performance events trigger evaluator → optimizer → memory update |
| **Query-Response** | Memory lookups | Agents query Postgres (creator profile, learned preferences) before generation |
| **Async Queue** | Multi-user, long-running tasks | Background jobs for discovery, research, and learning cycles |

### State Management

The `content_project.json` object serves as the **single source of truth** for each project:

```json
{
  "project_id": "uuid",
  "creator_id": "uuid",
  "status": "researching|framing|scripting|refining|complete",
  "topic": "...",
  "metadata": {
    "created_at": "timestamp",
    "updated_at": "timestamp",
    "version": 1
  },
  "stages": {
    "research": { "status": "complete", "output_path": "..." },
    "framing": { "status": "complete", "selected_frame": "..." },
    "outline": { "status": "complete", "output_path": "..." },
    "script": { "status": "draft", "output_path": "..." },
    "refinement": { "status": "pending" },
    "visuals": { "status": "pending" },
    "blog": { "status": "pending" }
  },
  "performance_data": null  // populated after publishing
}
```

**State Transitions:**
- Agents update their stage status atomically
- Failed stages can be retried without restarting the pipeline
- Human review checkpoints can pause/resume at any stage

---

## 🛡️ 10. Error Handling & Resilience

### Failure Modes

| Failure Type | Handling Strategy | Recovery |
|--------------|-------------------|----------|
| **Agent Timeout** | Configurable timeouts per agent (default: 5-10 min) | Retry with exponential backoff (max 3 attempts) |
| **LLM API Failure** | Circuit breaker pattern | Fallback to cached responses or alternative provider |
| **Invalid Output** | Validation gates after each stage | Agent re-runs with error feedback |
| **Memory Store Unavailable** | Graceful degradation | Use local cache, sync when available |
| **Partial Pipeline Failure** | Checkpointing at each stage | Resume from last successful stage |

### Quality Gates

Before advancing to the next stage, each agent must pass:
- **Format Validation**: Output matches expected schema
- **Content Quality**: Basic checks (non-empty, reasonable length, coherence)
- **Human Review Checkpoint** (optional): Creator can approve/reject before proceeding

---

## 🔍 11. Observability & Monitoring

### Metrics to Track

| Metric Category | Examples | Purpose |
|----------------|----------|---------|
| **Pipeline Health** | Stage completion rate, average time per stage, failure rate | System reliability |
| **Agent Performance** | Token usage, API latency, cost per project | Optimization & budgeting |
| **Content Quality** | Human edit frequency, approval rate, rejection reasons | Learning signal |
| **Learning Effectiveness** | Engagement improvement over time, prompt optimization impact | ROI of learning layer |

### Logging Strategy

- **Structured Logs**: JSON format with `project_id`, `stage`, `agent`, `timestamp`
- **Trace IDs**: Follow a single project through the entire pipeline
- **Error Logs**: Detailed context for debugging (input/output samples, error messages)

---

## 🔐 12. Security & Multi-Tenancy

### Isolation Requirements

- **Creator Data**: Strict isolation between creators (no cross-contamination)
- **API Keys**: Per-creator LLM API keys (or secure key management)
- **Creator Isolation**: Projects scoped by `creator_id` in Postgres
- **File Storage**: Project files scoped to creator directories

### Access Control

- Creator profiles and projects are only accessible by the owning creator
- System settings are global but can be overridden per creator
- Learning insights are aggregated but anonymized for cross-creator analysis

---

## 📊 13. Content Project Schema (MVP)

**Note:** Full project data is stored in Postgres `projects` table. This schema represents the JSONB structure.

### Project Data Structure (Postgres + JSON)

**Postgres `projects` table:**
- `id`, `creator_id`, `topic`, `status`, `verification_level`
- `created_at`, `updated_at`, `completed_at`
- `project_json` (JSONB): Lightweight metadata
- `outputs` (JSONB): Stage output paths and timestamps

**File System:**
- All project artifacts stored in `/projects/<project_id>/`
- File paths referenced in Postgres `outputs` JSONB column

### `outputs` JSONB Structure

```typescript
interface ProjectOutputs {
  topic_intake?: { path: string; completed_at: ISO8601 };
  research_collector?: { path: string; completed_at: ISO8601 };
  research_synthesizer?: { path: string; completed_at: ISO8601 };
  framing?: { path: string; selected: string; completed_at: ISO8601 };
  outline?: { path: string; completed_at: ISO8601 };
  script_draft?: { path: string; version: number; completed_at: ISO8601 };
  script_final?: { path: string; version: number; completed_at: ISO8601 };
  visual_plan?: { path: string; completed_at: ISO8601 };
  blog?: { path: string; completed_at: ISO8601 };
}
```

### `project_json` JSONB Structure

```typescript
interface ProjectMetadata {
  selected_topic?: string;
  verification_level?: 'critical' | 'high' | 'medium' | 'low';
  script_format?: 'full' | 'bullets' | 'mixed';
  video_id?: string;  // YouTube video ID after publishing
}
```

### Status Values (MVP)

```typescript
type ProjectStatus = 
  | 'topic_intake'
  | 'research_collecting'
  | 'research_synthesizing'
  | 'framing'
  | 'outline'
  | 'scripting'
  | 'refining'
  | 'visuals'
  | 'blog'
  | 'complete';
```

**Note:** Performance metrics stored in separate `performance_metrics` table. Script edits stored in separate `script_edits` table.

---

## 🎯 14. Human-in-the-Loop Checkpoints

While ACCE is designed for autonomy, strategic human review points ensure quality:

| Checkpoint | Stage | Action Required |
|------------|-------|-----------------|
| **Frame Selection** | After Framing Agent | Creator chooses preferred angle from options |
| **Outline Approval** | After Outline Agent | Creator can request revisions before scripting |
| **Script Review** | After Script Refiner | Creator edits final script (edits feed learning) |
| **Publish Decision** | After all stages | Creator approves for publication |

**Optional Checkpoints** (can be auto-approved):
- Research completeness
- Visual plan alignment
- Blog post quality
- Short-form content review (if enabled)

---

## 🚀 15. Scalability Considerations

### Horizontal Scaling

- **Stateless Agents**: Each agent can run on separate instances
- **Queue-Based**: Use message queues (RabbitMQ, SQS) for agent communication
- **Database Sharding**: Partition by `creator_id` for large multi-tenant deployments

### Vertical Scaling

- **Caching**: Aggressive caching of creator profiles and research outputs in Postgres
- **Batch Processing**: Learning layer updates can run in batches (not real-time)
- **Async Operations**: Non-blocking I/O for all external API calls

### Cost Optimization

- **Token Budgeting**: Per-project token limits with early termination
- **Caching**: Reuse research and framing outputs for similar topics
- **Selective Learning**: Only update prompts for high-performing content patterns

---

## ⚠️ 16. Implementation Challenges & Solutions

Real-world deployment of ACCE faces several critical challenges. This section outlines practical solutions for each.

### 🧠 Challenge 1: Hallucination & Factual Accuracy

**Problem:** LLMs can generate plausible but incorrect information, especially in research-heavy stages.

**Solutions:**

| Solution | Implementation | When to Use |
|----------|----------------|-------------|
| **RAG (Retrieval-Augmented Generation)** | Pre-index authoritative sources (papers, docs, verified content) in Postgres with full-text search. Research Collector queries RAG before generating. | Always for research stage (MVP: simple keyword search, post-MVP: vector search) |
| **Web Search API Integration** | Use Perplexity, Tavily, or Google Search API to fetch real-time, cited sources. Verify claims against search results. | For current events, trending topics |
| **Multi-Source Verification** | Research Collector and Insight Summarizer must cite 3+ independent sources for factual claims. Cross-reference before including in script. | For all factual statements |
| **Research Verification Pass** | Final verification step inside the Research Synthesizer; flags unverified claims and requests missing citations before handing off downstream. | Before framing/outline stages |
| **Source Attribution** | All research notes include source URLs, timestamps, and confidence scores. Script includes inline citations. | Always |
| **Human Review Gates** | Flag high-risk claims (statistics, medical info, financial advice) for creator review before inclusion. | For sensitive topics |

**Implementation Pattern (MVP):**
```python
# Research Collector with verification
def research_collector(topic, verification_level):
    # 1. Query RAG for historical knowledge (Postgres full-text search)
    rag_results = postgres_fulltext_search(topic, top_k=5)
    
    # 2. Web search for current information
    web_results = perplexity_api.search(topic, citations=True)
    
    # 3. Cross-reference and verify
    verified_facts = verification_pass.verify(rag_results + web_results)
    
    # 4. Generate research notes with citations
    return generate_research_notes(verified_facts, sources)
```

**RAG Corpus (MVP Implementation):**
- **Source of Truth:** Every time a project passes verification, its vetted research snippets are stored in the Postgres `research_cache` table (fields: `topic_hash`, `summary`, `source_url`, `source_type`, `collected_at`, `verification_level`).
- **Seeding the Corpus:** Foundational references (IRS publications, SEC bulletins, landmark studies) are ingested through a simple CLI that accepts Markdown/PDF extracts and writes them into the same table with `seeded=true`.
- **Refresh Policy:** Cache entries expire after 30 days for fast-moving topics, 180 days for evergreen references; expirations enforced by a nightly job.
- **Retrieval Flow:** Research Collector queries `research_cache` via Postgres full-text search before calling external APIs, ensuring previously verified facts are reused whenever possible.

**Topic-Specific Verification Rigor:**

Different topics and channel types require different levels of factual accuracy. The system adapts verification requirements based on topic sensitivity.

| Topic Category | Verification Level | Requirements | Example Topics |
|----------------|-------------------|--------------|----------------|
| **Legal/Financial** | **Critical** | 3+ authoritative sources, government/legal docs required, human review mandatory | Tax laws, regulations, financial advice |
| **Medical/Health** | **Critical** | Medical journals, verified health orgs, peer-reviewed sources only | Medical treatments, health claims |
| **Scientific** | **High** | Academic papers, peer-reviewed sources, expert verification | Scientific studies, research findings |
| **News/Current Events** | **Medium** | Multiple news sources, fact-checking sites, recent timestamps | Breaking news, current events |
| **Educational/How-To** | **Medium** | Verified guides, expert sources, cross-reference | Tutorials, explanations |
| **Opinion/Commentary** | **Low** | Basic source attribution, fact-check claims only | Personal opinions, commentary |
| **Entertainment** | **Low** | Minimal verification, source attribution optional | Entertainment news, gossip |

**Verification Rigor Configuration:**
```json
{
  "topic_categories": {
    "legal": {
      "verification_level": "critical",
      "min_sources": 3,
      "required_source_types": ["government", "legal_document", "academic"],
      "human_review_required": true,
      "citation_style": "inline_with_urls"
    },
    "medical": {
      "verification_level": "critical",
      "min_sources": 3,
      "required_source_types": ["medical_journal", "health_org", "peer_reviewed"],
      "human_review_required": true,
      "disclaimer_required": true
    },
    "educational": {
      "verification_level": "medium",
      "min_sources": 2,
      "required_source_types": ["expert", "verified_guide"],
      "human_review_required": false,
      "citation_style": "end_of_section"
    }
  },
  "channel_default": "medium",  // default for unclassified topics
  "auto_classify": true  // use topic parser to auto-detect category
}
```

**Implementation:**
- Topic Parser classifies topic into category (legal, medical, etc.)
- Research Collector adjusts source requirements based on category
- Research Synthesizer enforces verification level (min sources, source types) and performs the verification pass
- Script Generator includes appropriate disclaimers/citations based on category

**Example: Tax Law Topic**
```python
# Topic classified as "legal" → Critical verification
verification_config = {
    "min_sources": 3,
    "required_types": ["government", "legal_document"],
    "human_review": True
}

# Research Collector enforces stricter requirements
research = research_collector.collect(
    topic="tax deductions",
    verification_level="critical",
    min_sources=3,
    required_types=["government", "legal_document"]
)

# All facts must have government/legal sources
# Unverified claims are flagged for human review
# Script includes inline citations with URLs
```

---

### 🎭 Challenge 2: Inconsistent Tone & Voice (MVP)

**Problem:** Generated content may drift from creator's authentic voice, especially across multiple agents.

**MVP Solution: Learn from Edits Only**

**Approach:**
- No voice memory/embeddings in MVP
- System learns creator preferences from edit patterns
- Simple pattern matching (not semantic similarity)
- Weekly batch updates to creator profile

**Solutions:**

| Solution | Implementation | When to Use |
|----------|----------------|-------------|
| **Voice Style Guide (Learned)** | JSON document in Postgres `creators.profile_json`. Updated based on edit patterns. | Always - loaded before every generation |
| **Edit-Based Learning** | Track phrases creator removes/adds. Update style guide weekly based on patterns. | Learning layer (weekly batch) |
| **Per-Agent Tone Prompts** | Each agent has specialized tone prompt: "Research Collector/Synthesizer: neutral, factual. Script Generator: [learned creator voice]. Refiner: maintain [learned creator voice]." | All agents |
| **Simple Pattern Matching** | String matching for frequently removed/added phrases. Frequency analysis for preferences. | Edit analysis |

**Voice Style Guide Structure (Learned from Edits):**
```json
{
  "creator_id": "uuid",
  "tone_profile": {
    "formality": "casual",  // inferred from edits
    "sentence_length": "mixed",  // inferred from edits
    "learned_from_edits": true
  },
  "common_phrases": [
    "Let me break this down...",  // added by creator frequently
    "Here's the thing..."  // added by creator frequently
  ],
  "avoid_phrases": [
    "In conclusion...",  // removed by creator 80%+ of time
    "As we can see..."  // removed by creator frequently
  ],
  "updated_at": "timestamp"
}
```

**Implementation Pattern (MVP):**
```python
# Script Generator with learned voice
def script_generator(outline, creator_profile):
    # 1. Load learned style guide from Postgres
    style_guide = creator_profile['profile_json']
    
    # 2. Build prompt with learned style guide
    prompt = f"""
    Style Guide: {style_guide['tone_profile']}
    Common phrases: {style_guide['common_phrases']}
    Avoid phrases: {style_guide['avoid_phrases']}
    Generate script matching this voice...
    """
    
    # 3. Generate with tone control
    draft = llm.generate(prompt, temperature=0.7)
    
    return draft

# Weekly learning batch job
def update_style_guide_from_edits(creator_id):
    # Analyze edits from past week
    edits = get_recent_edits(creator_id, days=7)
    
    # Find patterns
    removed_phrases = find_frequently_removed_phrases(edits, threshold=0.8)
    added_phrases = find_frequently_added_phrases(edits, threshold=0.5)
    
    # Update creator profile
    update_creator_profile(creator_id, {
        "avoid_phrases": removed_phrases,
        "common_phrases": added_phrases
    })
```

**Post-MVP Enhancement:**
- Vector embeddings for voice memory (see `acce-future-roadmap.md`)
- Semantic similarity for style matching
- Real-time style updates (not weekly batch)

---

### 💰 Challenge 3: API Costs & Rate Limits

**Problem:** LLM API calls are expensive. High token usage and rate limits can block production.

**Solutions:**

| Solution | Implementation | Impact |
|----------|----------------|--------|
| **Aggressive Caching** | Cache research results by topic hash in Postgres. Cache script drafts for similar outlines. | 40-60% cost reduction |
| **Smart Caching Strategy** | Cache at multiple levels: (1) Research by topic (Postgres), (2) Frames by research hash, (3) Outlines by frame, (4) Scripts by outline hash. | 50-70% reduction |
| **Token Budgeting** | Set per-stage token limits. Research: 10k, Script: 20k, Refinement: 5k. Early termination if quality threshold met. | 20-30% reduction |
| **Model Tier Selection** | Use GPT-3.5 for research/outline, GPT-4 only for script generation and refinement. | 60-70% cost reduction |
| **Batch Processing** | Queue multiple projects, batch API calls where possible. Use async processing to maximize throughput. | Better rate limit utilization |
| **Local Model Fallback** | Use Ollama/vLLM for non-critical stages (visual planning, blog adaptation) when API limits hit. | Zero cost for fallback stages |
| **Heuristic Pre-Filtering** | Use simple rules/heuristics before expensive LLM calls. E.g., topic relevance scoring, duplicate detection. | 10-15% reduction |
| **Incremental Generation** | Generate script in chunks, cache each chunk. Reuse chunks for similar sections. | 30-40% reduction for long scripts |

**Caching Architecture (MVP - Postgres + File System):**
```python
# Multi-level caching in Postgres
cache_layers = {
    "research": {
        "table": "research_cache",
        "key": hash(topic + creator_id),
        "ttl": 30_days,  # Research doesn't change much
        "hit_rate_target": 0.4
    },
    "frames": {
        "table": "frames_cache",
        "key": hash(research_hash + creator_id),
        "ttl": 7_days,
        "hit_rate_target": 0.3
    },
    "outlines": {
        "table": "outlines_cache",
        "key": hash(frame_hash + creator_id),
        "ttl": 3_days,
        "hit_rate_target": 0.2
    },
    "scripts": {
        "table": "scripts_cache",
        "key": hash(outline_hash + profile_version),
        "ttl": 1_day,  # Scripts are more unique
        "hit_rate_target": 0.1
    }
}
```

**Cost Optimization Strategy:**
- **MVP Phase**: Start with GPT-3.5 for all stages, aggressive caching, simple heuristics
- **Production Phase**: GPT-4 for script generation only, multi-level caching, token budgets
- **Scale Phase**: Hybrid (GPT-4 + local models), batch processing, incremental generation

---

### 🔄 Challenge 4: Feedback Integration & Learning Loop

**Problem:** Converting creator edits and performance metrics into actionable improvements is complex.

**Solutions:**

| Solution | Implementation | Learning Signal |
|----------|----------------|-----------------|
| **Edit Tracking** | Capture all creator edits (additions, deletions, modifications) with context (stage, section, timestamp). Store in `human_edits` array. | High-quality signal |
| **Edit Pattern Analysis** | Identify recurring edit patterns: "Creator always removes X type of phrase" → update style guide. "Creator always adds Y" → enhance prompts. | Pattern recognition |
| **Performance Correlation** | Correlate performance metrics (CTR, retention) with specific script elements (hook style, structure, tone). Identify winning patterns. | Quantitative signal |
| **A/B Testing Framework** | Post-MVP: Generate 2-3 variations of key elements (hook, structure). Track which performs better. | Experimental signal (see `acce-future-roadmap.md`) |
| **Incremental Prompt Updates** | Don't overhaul prompts. Make small, testable changes. Track improvement per change. Rollback if regression. | Safe iteration |
| **Feedback Prioritization** | Weight feedback by: (1) Creator edits (highest), (2) Performance metrics (high), (3) Pattern frequency (medium). | Signal quality |
| **Learning Velocity Control** | Don't update too fast. Wait for 3-5 data points before changing prompts. Use moving averages to smooth changes. | Stability |

**Feedback Integration Flow:**
```python
# Learning loop implementation
def integrate_feedback(project, performance_data):
    # 1. Collect signals
    signals = {
        "human_edits": extract_edit_patterns(project.human_edits),
        "performance": performance_data,
        "rejection_reasons": project.rejection_reasons
    }
    
    # 2. Analyze patterns
    patterns = analyze_patterns(signals)
    # e.g., "Creator removes 80% of phrases starting with 'In conclusion'"
    
    # 3. Generate hypotheses
    hypotheses = generate_hypotheses(patterns)
    # e.g., "Remove 'In conclusion' phrases from style guide"
    
    # 4. Test incrementally
    for hypothesis in hypotheses:
        if hypothesis.confidence > 0.8 and hypothesis.impact == "high":
            apply_change(hypothesis)
            log_change(hypothesis, timestamp)
    
    # 5. Update creator profile and prompts
    update_creator_profile(creator_id, patterns)  # Update profile_json in Postgres
    update_prompt_templates(hypotheses)  # Store in learning_log
```

**Learning Velocity:**
- **Fast Learning**: Human edits (immediate style guide updates)
- **Medium Learning**: Performance patterns (weekly prompt adjustments)
- **Slow Learning**: Long-term trends (monthly heuristic updates)

---

### 🔍 Challenge 5: Quality Assurance & Validation

**Problem:** Ensuring output quality before creator review requires automated checks.

**Solutions:**

| Solution | Implementation | Quality Gate |
|----------|----------------|--------------|
| **Format Validation** | JSON schema validation, markdown structure checks, required fields present. | Always |
| **Content Quality Checks** | Length validation, coherence scoring, readability metrics, duplicate detection. | Always |
| **Factual Verification** | Cross-reference claims against research sources. Flag unverified statements. | Research, Script stages |
| **Tone Consistency Scoring** | Compare generated content to learned style guide (from edits). Basic pattern matching. | Script stages (MVP: simple, post-MVP: semantic) |
| **Structure Validation** | Verify outline follows required structure (hook → context → points → summary). | Outline, Script stages |
| **Citation Completeness** | Ensure all factual claims have source citations. Flag missing citations. | Research, Script stages |
| **Human Review Triggers** | Auto-flag content that: (1) Contains sensitive topics, (2) Has low confidence scores, (3) Deviates significantly from style. | All stages |

**Quality Gate Implementation:**
```python
def quality_gate(stage_output, stage_type):
    checks = {
        "format": validate_format(stage_output),
        "content": validate_content(stage_output),
        "tone": validate_tone(stage_output) if stage_type == "script" else None,
        "facts": validate_facts(stage_output) if stage_type in ["research", "script"] else None
    }
    
    if all(checks.values()):
        return {"passed": True, "score": calculate_score(checks)}
    else:
        return {
            "passed": False,
            "failures": [k for k, v in checks.items() if not v],
            "requires_human_review": any_failures_critical(checks)
        }
```

---

### 🚦 Challenge 6: Rate Limiting & API Reliability

**Problem:** External API rate limits and downtime can block the pipeline.

**Solutions:**

| Solution | Implementation | Resilience |
|----------|----------------|------------|
| **Circuit Breaker Pattern** | Track API failure rate. Open circuit after 5 failures in 60s. Fallback to cached/local models. | High |
| **Exponential Backoff** | Retry failed API calls with exponential backoff (1s, 2s, 4s, 8s, max 3 retries). | Medium |
| **Multi-Provider Fallback** | Post-MVP: Support OpenAI, Anthropic, local models. Switch providers if one fails. | High (see `acce-future-roadmap.md`) |
| **Request Queuing** | Queue API requests, respect rate limits. Process queue with rate limit awareness. | High |
| **Graceful Degradation** | If API unavailable, use cached results or simplified heuristics. Don't fail entire pipeline. | Medium |
| **Rate Limit Monitoring** | Track API usage, predict when limits will hit. Proactively switch to alternative provider. | Medium |

---

### 📊 Challenge 7: Monitoring & Debugging

**Problem:** Understanding why agents make certain decisions is crucial for improvement.

**Solutions:**

| Solution | Implementation | Visibility |
|----------|----------------|------------|
| **Decision Logging** | Log all agent decisions with: input, output, reasoning, confidence scores, alternatives considered. | High |
| **Trace IDs** | Follow a single project through entire pipeline. Correlate logs across agents. | High |
| **Performance Metrics** | Track per-agent: latency, token usage, cost, success rate, quality scores. | High |
| **A/B Test Tracking** | Post-MVP: Log which variations were tested, which won, why. Enable rollback if needed. | Medium (see `acce-future-roadmap.md`) |
| **Error Context** | Capture full context on failures: input, output, error message, stack trace, agent state. | High |

---

## 🎯 MVP Implementation Priority

**MVP Scope (Must Have):**
1. ✅ Basic RAG for research verification (Postgres full-text search)
2. ✅ Edit-based style learning (no voice memory/embeddings)
3. ✅ Aggressive caching in Postgres (research, frames)
4. ✅ Edit tracking via file versioning + basic pattern analysis
5. ✅ Format/content quality gates
6. ✅ YouTube API v3 integration + manual fallback
7. ✅ Sequential Python orchestration
8. ✅ Postgres + JSON file storage only

**Post-MVP Features:**
See `acce-future-roadmap.md` for:
- 3-agent topic input layer
- 3-agent research module
- Vector DB and voice memory
- A/B testing framework
- Advanced monitoring
- Workflow graph orchestration

---

## 🔍 Critical Architecture Analysis

This section provides an honest evaluation of the architecture decisions, identifying what's optimal, what might be over-engineered, and suggesting simplifications.

### ✅ What's Excellent & Necessary

1. **Topic-Specific Verification Rigor** ⭐ **Critical**
   - **Why**: Legal/financial content cannot have errors. This is non-negotiable.
   - **Impact**: Prevents costly mistakes and legal issues.
   - **Verdict**: Must-have, well-designed.

2. **Script Format Flexibility** ⭐ **High Value**
   - **Why**: Different creators have different workflows. Your mixed format preference is common.
   - **Impact**: Increases adoption and creator satisfaction.
   - **Verdict**: Must-have, low complexity.

3. **Research Module Separation** ⭐ **Good Pattern, But...**
   - **Why**: Separation of concerns is good. Deduplication and organization are critical.
   - **MVP**: 2 agents (Collector + Synthesizer) - sufficient for MVP
   - **Future**: Can split to 3 agents when needed (see `acce-future-roadmap.md`)
   - **Verdict**: MVP approach is optimal - start simple, split when needed.

### ⚠️ What Might Be Over-Engineered (MVP Perspective)

1. **Topic Input Layer** - **Simplified for MVP**

   **MVP**: Single "Topic Intake" agent (combines parsing + selection)
   - If user provides topic → parse + validate
   - If user wants discovery → trigger async discovery, then select
   
   **Future**: Can split to 3 agents when needed (see `acce-future-roadmap.md`)

2. **Research Module** - **Simplified for MVP**

   **MVP**: 2 agents (Research Collector + Research Synthesizer)
   - Research Collector → gathers sources
   - Research Synthesizer → does summarization + deduplication + clustering
   
   **Future**: Can split Synthesizer to 2 agents when needed (see `acce-future-roadmap.md`)

3. **Expandable Bullets Feature** - **Post-MVP**

   **Analysis**:
   - Full/bullets/mixed formats are essential
   - Expandable bullets add UI complexity (HTML details tags, rendering)
   - Can be added post-MVP
   
   **Recommendation**: Support full/bullets/mixed in MVP. Add expandable in v2.

### 🎯 MVP Architecture (Final)

**Production Pipeline (MVP):**

| Stage | Agent | Function | Notes |
|-------|--------|----------|-------|
| **1** | `Topic Intake` | Parses user topic OR triggers discovery, handles selection | Combined Parser+Selector |
| **2a** | `Research Collector` | Gathers sources (web search + RAG) | Keep separate (slow I/O) |
| **2b** | `Research Synthesizer` | Summarizes, deduplicates, clusters | Combined Summarizer+Cluster |
| **3** | `Framing Agent` | Suggests creative angles | Keep as-is |
| **4** | `Outline Agent` | Builds narrative structure | Keep as-is |
| **5** | `Script Generator` | Generates script (full/bullets/mixed) | Keep as-is |
| **6** | `Script Refiner` | Improves clarity, pacing | Keep as-is |
| **7** | `Visual Planner` | Recommends visuals | Keep as-is |
| **8** | `Blog Adapter` | Converts to blog post | Keep as-is |

**Benefits of MVP Simplification:**
- **Reduced Latency**: 2 fewer sequential stages
- **Lower Cost**: Fewer LLM API calls
- **Faster MVP**: Less to build and test
- **Easier Debugging**: Fewer moving parts
- **Simplified Storage**: Postgres + JSON files only

**When to Enhance (Post-MVP):**
- Split Topic Intake to 3 agents when discovery becomes sophisticated (see `acce-future-roadmap.md`)
- Split Research Synthesizer to 3 agents when advanced deduplication needed (see `acce-future-roadmap.md`)
- Add short-form content generation (see `acce-future-roadmap.md`)

### 📊 Complexity vs. Value Matrix

| Feature | Complexity | Value | MVP? | Phase |
|---------|------------|-------|------|-------|
| Topic-Specific Verification | Medium | Critical | ✅ Yes | Phase 1 |
| Script Format (full/bullets/mixed) | Low | High | ✅ Yes | Phase 1 |
| 3-Agent Research Module | High | High | ❌ Post-MVP | See roadmap |
| 3-Agent Topic Input | Medium | Medium | ❌ Post-MVP | See roadmap |
| Expandable Bullets | Medium | Low | ❌ Post-MVP | See roadmap |
| Short-Form Content | Medium | Medium | ❌ Post-MVP | See roadmap |

### 🎓 Key Insights

1. **Research Module Approach**: Deduplication and organization are critical. MVP uses 2 agents (sufficient), can split to 3 post-MVP.

2. **Topic Input Simplification**: Most creators provide topics directly. Single agent handles MVP needs, can split to 3 post-MVP.

3. **Verification Rigor Is Non-Negotiable**: Legal/financial content needs strict verification. This is critical for MVP.

4. **Script Format Flexibility Is Essential**: Different creators need different formats. This is low-complexity, high-value for MVP.

5. **Storage Consolidation**: Postgres + JSON files simplifies operations significantly. No need for multiple storage systems in MVP.

### 💡 MVP Architecture Summary

**MVP Architecture (Simplified)**:
- 1 Topic Intake agent (handles parsing + selection)
- 2 Research agents (Collector + Synthesizer)
- Keep everything else as-is

**Post-MVP Evolution**:
- Split Topic Intake when discovery becomes more sophisticated
- Split Research Synthesizer when you need advanced deduplication/clustering
- Add expandable bullets when UI supports it

**The architecture you suggested is excellent for production, but starting simpler will:**
- Get you to market faster
- Reduce initial complexity
- Allow you to learn what actually needs to be split vs. combined
- Save costs during early iterations

---
