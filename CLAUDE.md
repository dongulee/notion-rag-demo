# SaigeRAG — VoC 이력 조회 기반 조치방안 안내 Agent

## 프로젝트 개요
CS Engineer가 고객 문의(로그, 이메일 등)를 입력하면 사내 Notion 문서 기반 RAG를 통해
유사 VoC 이력과 과거 조치방안을 검색하고, 고객 전달용 PDF 가이드를 자동 생성합니다.

## 사용법
- `/voc-search '<증상 또는 로그>'` — 유사 VoC 이력 검색 + 조치방안 표시
- `/voc-guide` — 이전 검색 결과 기반 고객 안내용 PDF 가이드 생성

## 기술 스택
- **벡터DB**: Weaviate v4 (사내 인스턴스, `text2vec-transformers` + `reranker-transformers`)
- **컬렉션명**: `NotionDocument` (general purpose)
- **검색 전략**: vector similarity (`near_text`) → cross-encoder rerank → top-k 반환
- **PDF**: fpdf2 + NanumGothic.ttf 번들
- **상태 공유**: `.saige/last_search.json` (Skill 간 자동 저장/로드)

## 환경 변수 (.env)
```
WEAVIATE_URL=http://<host>:8080       # http (사내 서버)
WEAVIATE_GRPC_URL=http://<host>:50051 # gRPC 포트 (방화벽 열려 있어야 함)
WEAVIATE_API_KEY=                     # anonymous access — 불필요
NOTION_API_TOKEN=...
NOTION_PAGE_ID=...
```

## 세부 문서 참조
- [`src/CLAUDE.md`](src/CLAUDE.md) — 스크립트별 역할, 실행 방법, 파이프라인 흐름
- [`data/CLAUDE.md`](data/CLAUDE.md) — 데이터 디렉토리 구조, 포맷, 현황
