# data/ — 데이터 디렉토리

> 이 디렉토리 전체는 `.gitignore`에 포함됩니다.

## 구조
```
data/
  notion_content/   # 크롤링 원본 (MD + 첨부파일)
  raw/              # parse_notion_md.py 출력 (JSON)
  chunks/           # chunk_documents.py 출력 (JSON)
```

---

## notion_content/
Notion 페이지를 크롤링한 원본 파일들.

| 파일 패턴 | 설명 |
|-----------|------|
| `{32자 hex}.md` | Notion 페이지 본문 (마크다운) |
| `{hash}_{원본명}.png` | 페이지 첨부 이미지 |
| `{hash}_{원본명}.txt` | 페이지 첨부 텍스트/로그 |
| `{hash}_{원본명}.eml` | 첨부 이메일 |
| `{hash}_{원본명}.zip` | 기타 첨부파일 |

- **현황**: MD 파일 79개, 첨부파일 114개
- **파이프라인에서 사용**: `parse_notion_md.py`가 32자 hex `.md`만 처리 (첨부파일 스킵)

---

## raw/
`parse_notion_md.py` 출력. 파일당 하나의 Notion 페이지.

**파일명**: `{page_id}.json` (32자 hex)

**포맷**:
```json
{
  "page_id": "2084418ac858807bb56dd57f2869b781",
  "title": "페이지 첫 번째 # 헤딩",
  "url": "",
  "last_edited": "",
  "blocks": [
    {"type": "heading_1", "text": "...", "children": []},
    {"type": "paragraph", "text": "...", "children": []}
  ]
}
```

- **현황**: 76개 JSON (3개 빈 콘텐츠로 skip)
- **block type**: `heading_1`, `heading_2`, `heading_3`, `paragraph`

---

## chunks/
`chunk_documents.py` 출력. 단일 파일 `chunks.json`.

**포맷** (배열):
```json
[
  {
    "chunk_id": "uuid",
    "source_page_id": "2084418ac858807bb56dd57f2869b781",
    "title": "페이지 제목",
    "section_path": "상위헤딩 > 하위헤딩",
    "content": "청킹된 본문 텍스트",
    "chunk_index": 0,
    "date": "2026-04-02",
    "source_url": ""
  }
]
```

- **현황**: 총 676개 청크, 평균 82 tokens
- **Weaviate 적재 완료**: `NotionDocument` 컬렉션 676개 오브젝트
