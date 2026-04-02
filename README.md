# notion-rag-demo

> RAG demo pipeline that indexes Notion pages into Weaviate and retrieves similar documents via semantic search + cross-encoder reranking.

Notion 페이지를 크롤링하여 Weaviate 벡터DB에 적재하고, 자연어 쿼리로 유사 문서를 검색한 뒤 PDF 리포트를 생성하는 RAG 파이프라인 데모입니다.

**Claude Code 스킬**로 동작하며, 검색부터 PDF 출력까지 두 커맨드로 시연할 수 있습니다.

---

## 데모 시나리오

CS 엔지니어가 고객 문의(증상, 로그, 이메일)를 입력하면 유사 이력을 검색하고 고객 전달용 PDF를 자동 생성하는 워크플로를 시연합니다.

```
고객 문의 입력 (증상 / 로그 / 이메일)
        ↓
/voc-search '<입력 텍스트>'
  → 핵심 키워드 추출 → Weaviate 벡터 검색 → cross-encoder reranking
  → 유사 이력 상위 5건 출력 (제목 / 증상 요약 / 조치방안 / 유사도)
        ↓
/voc-guide
  → 검색 결과를 비기술적 언어로 재구성
  → 단계별 조치 안내 PDF 생성
```

---

## 기술 스택

| 구성 요소 | 내용 |
|-----------|------|
| 벡터DB | [Weaviate v4](https://weaviate.io/) |
| Embedding | `text2vec-transformers` (로컬 모델) |
| Reranking | `reranker-transformers` (cross-encoder, 로컬 모델) |
| 데이터 소스 | Notion (마크다운 크롤링) |
| PDF 생성 | fpdf2 + NanumGothic 폰트 |
| 실행 환경 | Python 3.11+, [uv](https://docs.astral.sh/uv/), Claude Code |

---

## 요구사항

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- [Claude Code](https://claude.ai/code)
- Weaviate 인스턴스 (`text2vec-transformers` + `reranker-transformers` 모듈 활성화)

### Weaviate docker-compose 최소 구성 예시

```yaml
services:
  weaviate:
    image: semitechnologies/weaviate:latest
    ports:
      - "8080:8080"
      - "50051:50051"
    environment:
      DEFAULT_VECTORIZER_MODULE: text2vec-transformers
      ENABLE_MODULES: text2vec-transformers,reranker-transformers
      TRANSFORMERS_INFERENCE_API: http://t2v-transformers:8080
      RERANKER_INFERENCE_API: http://reranker-transformers:8080
      AUTHENTICATION_ANONYMOUS_ACCESS_ENABLED: "true"

  t2v-transformers:
    image: semitechnologies/transformers-inference:sentence-transformers-multi-qa-MiniLM-L6-cos-v1

  reranker-transformers:
    image: semitechnologies/reranker-transformers:cross-encoder-ms-marco-MiniLM-L-6-v2
```

---

## 설치

```bash
git clone https://github.com/<your-username>/notion-rag-demo.git
cd notion-rag-demo

# 의존성 설치
uv sync
```

---

## 환경 변수 설정

```bash
cp .env.example .env
```

`.env` 파일을 열어 값을 채워주세요:

```env
WEAVIATE_URL=<your-weaviate-url>
WEAVIATE_GRPC_URL=<your-weaviate-grpc-url>
WEAVIATE_API_KEY=<api-key-or-leave-empty>
NOTION_API_TOKEN=<your-notion-token>
NOTION_PAGE_ID=<target-notion-page-id>
```

---

## 데이터 적재 파이프라인

Notion에서 크롤링한 마크다운 파일을 `data/notion_content/`에 준비한 뒤 아래 순서로 실행합니다.

```bash
# Step 1: Notion MD → raw JSON
uv run python src/scripts/parse_notion_md.py \
  --input-dir data/notion_content/ --output-dir data/raw/

# Step 2: raw JSON → chunks
uv run python src/scripts/chunk_documents.py \
  --input-dir data/raw/ --output-dir data/chunks/

# Step 3: Weaviate 적재 (첫 실행 시 --recreate)
uv run python src/scripts/embed_and_load.py --recreate
```

---

## Claude Code 스킬 사용법

Claude Code에서 아래 커맨드로 시연합니다.

```
/voc-search '서버 재부팅 후 에이전트 연결 실패 오류'
```

```
/voc-guide
```

`/voc-search` 결과는 `.saige/last_search.json`에 자동 저장되며, `/voc-guide`가 이를 불러와 PDF를 생성합니다.

---

## 디렉토리 구조

```
notion-rag-demo/
├── src/
│   ├── scripts/
│   │   ├── parse_notion_md.py    # Notion MD → raw JSON
│   │   ├── chunk_documents.py    # raw JSON → chunks
│   │   ├── embed_and_load.py     # chunks → Weaviate
│   │   ├── voc_search.py         # 벡터 검색 + reranking
│   │   └── voc_generate_pdf.py   # PDF 리포트 생성
│   └── saige_mcp/                # MCP 서버 모듈 (확장용)
├── .claude/commands/             # Claude Code 커맨드 정의
├── assets/fonts/                 # NanumGothic.ttf
├── data/                         # 크롤링 데이터 및 중간 산출물 (gitignore)
├── output/                       # 생성된 PDF (gitignore)
└── .env.example
```

---

## 라이선스

MIT
