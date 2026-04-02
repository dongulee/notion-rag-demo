# notion-rag-demo — Notion 기반 RAG 파이프라인 데모

## 프로젝트 개요
Notion 페이지를 크롤링하여 Weaviate 벡터DB에 적재하고,
자연어 쿼리로 유사 문서를 검색한 뒤 PDF 리포트를 생성하는 RAG 파이프라인 데모입니다.

Notion → Markdown → Chunking → Weaviate (embedding + rerank) → 검색 → PDF 출력까지
전 과정을 로컬 transformer 모델만으로 구성한 것이 특징입니다.

## 데모 시나리오

이 프로젝트는 **CS 엔지니어가 고객 문의를 접수했을 때** 유사 이력을 빠르게 찾아 대응하는 워크플로를 시연합니다.

```
고객 문의 (증상 로그 / 이메일)
        ↓
/voc-search '<입력 텍스트>'
  → Claude가 핵심 증상·키워드 추출
  → Weaviate near_text 검색 (top-k * 3 후보)
  → cross-encoder reranking → 상위 5건 반환
  → 각 결과: 제목 / 증상 요약 / 조치방안 / 유사도 출력
        ↓  (검색 결과는 .saige/last_search.json에 자동 저장)
/voc-guide
  → 검색 결과를 비기술적 언어로 재구성
  → 단계별 조치 안내 PDF 생성 (output/ 저장)
  → 고객 전달용 파일 경로 안내
```

두 커맨드는 상태 파일(`.saige/last_search.json`)로 연결되므로, `/voc-search` 후 별도 인자 없이 `/voc-guide`를 실행하면 됩니다.

## 사용법
- `/voc-search '<쿼리 또는 증상>'` — 유사 문서 검색 + 관련 내용 표시
- `/voc-guide` — 이전 검색 결과 기반 PDF 리포트 생성

## 기술 스택
- **벡터DB**: Weaviate v4 (`text2vec-transformers` + `reranker-transformers`)
- **컬렉션**: `NotionDocument`
- **검색 전략**: vector similarity (`near_text`) → cross-encoder rerank → top-k 반환
- **PDF**: fpdf2 + NanumGothic.ttf 번들
- **상태 공유**: `.saige/last_search.json` (Skill 간 자동 저장/로드)

## 환경 변수 (.env)
```
WEAVIATE_URL=<your-weaviate-url>
WEAVIATE_GRPC_URL=<your-weaviate-grpc-url>
WEAVIATE_API_KEY=<your-api-key-or-empty>
NOTION_API_TOKEN=<your-notion-token>
NOTION_PAGE_ID=<your-page-id>
```

## 세부 문서 참조
- [`src/CLAUDE.md`](src/CLAUDE.md) — 스크립트별 역할, 실행 방법, 파이프라인 흐름
- [`data/CLAUDE.md`](data/CLAUDE.md) — 데이터 디렉토리 구조 및 포맷
