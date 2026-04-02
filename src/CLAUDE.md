# src/ — 스크립트 및 모듈

## 구조
```
src/
  scripts/       # Bash 호출용 Python 스크립트 (파이프라인 각 단계)
  saige_mcp/     # MCP 서버 모듈 (추후 확장용)
```

---

## src/scripts/ — 데이터 적재 파이프라인

### 파이프라인 흐름
```
data/notion_content/*.md
        ↓  parse_notion_md.py   (Step 1)
data/raw/{page_id}.json
        ↓  chunk_documents.py   (Step 2)
data/chunks/chunks.json
        ↓  embed_and_load.py    (Step 3)
Weaviate NotionDocument collection
```

### 실행 순서
```bash
# Step 1: Notion MD → raw JSON
uv run python src/scripts/parse_notion_md.py \
  --input-dir data/notion_content/ --output-dir data/raw/

# Step 2: raw JSON → chunks
uv run python src/scripts/chunk_documents.py \
  --input-dir data/raw/ --output-dir data/chunks/

# Step 3: chunks → Weaviate (첫 실행 또는 재적재 시 --recreate)
uv run python src/scripts/embed_and_load.py --recreate
```

---

### 스크립트 상세

#### `parse_notion_md.py`
크롤링된 Notion 마크다운 파일을 `chunk_documents.py`가 읽을 수 있는 JSON 블록 구조로 변환.

- **입력**: `data/notion_content/*.md`
- **출력**: `data/raw/{page_id}.json`
- **페이지 식별**: 파일명이 32자 hex인 것만 Notion 페이지로 처리 (첨부파일 제외)
- **제목 추출**: 첫 번째 `#` 헤딩 사용
- **변환 규칙**:
  - `# / ## / ###` → `heading_1/2/3` 블록
  - 마크다운 테이블 → `key: value` 텍스트 paragraph
  - 이미지 참조(`![...]`) → 스킵
  - HTML 태그 제거
- **옵션**: `--input-dir`, `--output-dir`

#### `chunk_documents.py`
raw JSON의 블록 구조를 헤딩 경계 기준으로 청킹.

- **입력**: `data/raw/*.json`
- **출력**: `data/chunks/chunks.json`
- **청킹 방식**: 헤딩별 섹션 분리 → 토큰 수 기준 분할
- **옵션**: `--max-tokens` (기본 1000), `--min-tokens` (기본 50)
- **청크 필드**: `chunk_id`, `source_page_id`, `title`, `section_path`, `content`, `chunk_index`, `date`, `source_url`

#### `embed_and_load.py`
청크를 Weaviate에 벡터화하여 적재.

- **입력**: `data/chunks/chunks.json`
- **컬렉션**: `NotionDocument`
- **Vectorizer**: `text2vec-transformers` (multi-qa-MiniLM-L6-cos-v1)
- **Reranker**: `reranker-transformers` (cross-encoder-ms-marco-MiniLM-L-6-v2)
- **연결**: `skip_init_checks=True` (gRPC 헬스체크 우회), anonymous access
- **옵션**: `--recreate` (컬렉션 재생성), `--collection` (기본 `NotionDocument`)

#### `voc_search.py`
Weaviate에서 유사 VoC 이력 검색 후 reranking.

- **검색 전략**: `near_text` (fetch `top_k * 3`) → `Rerank(prop="content")` → top-k 반환
- **출력**: JSON (`query`, `results[]`) + `.saige/last_search.json` 자동 저장
- **옵션**: `--query` (필수), `--top-k` (기본 5)

#### `voc_generate_pdf.py`
`.saige/last_search.json` 기반 고객 안내용 PDF 생성.

- **입력**: `.saige/last_search.json`
- **출력**: `output/` 디렉토리
- **폰트**: `assets/fonts/NanumGothic.ttf`

---

## src/saige_mcp/
MCP 서버 모듈. 현재 `__init__.py`만 존재 (추후 확장 예정).
