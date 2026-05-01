# Project Workflow: Hindi Grammarly (HEGC)

This document outlines the end-to-end workflow of the Hindi Grammar and Spell Checker project, from user input to the final suggestion display.

## 1. System Architecture Overview

The project follows a classic **Client-Server** architecture with specialized NLP integration:

- **Frontend**: React (Vite + Tailwind CSS). Provides the interactive editor and real-time feedback.
- **Backend**: FastAPI (Python). Manages the processing pipeline and coordinates between linguistic rules and AI.
- **NLP Engine**: 
  - **Stanza**: For Part-of-Speech (POS) tagging and dependency parsing.
  - **IndicNLP**: For Hindi-specific normalization and tokenization.
- **AI Integration**: **Gemini Flash (2.0)**. Handles stylistic and complex structural suggestions that deterministic rules cannot catch.

---

## 2. Theoretical Workflow Diagram

```mermaid
graph TD
    A[User Inputs Text] --> B[Frontend: Debounced API Call]
    B --> C[Backend: /check Endpoint]
    
    subgraph "Processing Pipeline"
    C --> D[Normalization & Tokenization]
    D --> E1[Deterministic Grammar Rules]
    D --> E2[Dictionary Spell Checker]
    D --> E3[Gemini LLM Style Check]
    
    E1 --> F[Stanza POS Tagging]
    E2 --> G[Frequency-based Dictionary]
    E3 --> H[Rate-limited API Call]
    
    F --> I[Error Collection]
    G --> I
    H --> I
    
    I --> J[Deduplication & Prioritization]
    end
    
    J --> K[JSON Response: Errors + Stats]
    K --> L[Frontend: Editor Highlighting]
    L --> M[User Fixes: /fix or /fix_all]
```

---

## 3. Step-by-Step Processing

### Phase 1: Request & Normalization
1. The user types in the React editor. After a short delay (debouncing), the frontend sends a POST request to `/check`.
2. The backend performs **Unicode Normalization** to ensure inconsistent Hindi character encodings (like Nuqta variations) are standardized.
3. The text is split into tokens (words and punctuation) using the **IndicNLP tokenizer**.

### Phase 2: Concurrent Analysis
The system analyzes the tokens using three distinct modules:

1.  **Grammar Rule Engine (`rules.py`)**:
    - Uses **Stanza** to understand the role of each word (Noun, Verb, Adjective).
    - Checks for:
        - **Gender Agreement**: e.g., "अच्छा लड़की" (Masculine Adj + Feminine Noun).
        - **Vibhakti Matches**: Correct usage of "ने", "को", "का/के/की".
        - **Verb Conjugation**: Subject-verb agreement in number and gender.
2.  **Spelling Module (`spell.py`)**:
    - Compares every word against a high-frequency Hindi dictionary (`hindi_dict.json`).
    - Suggests corrections based on character distance for unknown words.
3.  **AI Style Module (`gemini.py`)**:
    - If enabled, the text is sent to **Gemini Flash**.
    - Gemini focuses strictly on **Style and Structure** (e.g., word order, redundant phrasing) to avoid overlapping with basic grammar rules.
    - Implements exponential back-off to handle rate limits (429 errors).

### Phase 3: Resolution & Response
1.  **Deduplication**: If multiple modules flag the same word (e.g., a spelling error that also breaks a grammar rule), the system prioritizes them based on a hierarchy:
    - **Grammar** (Highest Priority)
    - **Spelling**
    - **Style** (Lowest Priority)
2.  **Scoring**: A readability score is calculated based on error density.
3.  **Final Response**: Returns a list of error objects, each containing:
    - `start` / `end`: Character offsets for highlighting.
    - `message`: User-friendly explanation in Hindi.
    - `suggestions`: List of replacement options.

### Phase 4: Correction
- When a user clicks a suggestion, the frontend calls `/fix`.
- The backend applies the specific string replacement at the correct character offset and returns the updated text.
- Alternatively, `/fix_all` applies all top suggestions in reverse order to maintain index integrity.

---

## 4. Key Technologies
| Component | Technology | Role |
| :--- | :--- | :--- |
| **UI** | React + Tailwind | Interactive Hindi editor with Dark Mode |
| **API** | FastAPI | High-performance asynchronous backend |
| **NLP** | Stanza (Stanford) | Deep linguistic analysis (POS, Lemma) |
| **LLM** | Gemini 2.0 Flash | Advanced stylistic improvements |
| **Data** | JSON Dictionaries | Offline spell-checking resource |
