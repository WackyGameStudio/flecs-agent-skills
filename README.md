# Flecs Agent Skills (`v0.1.0`)

[Flecs v4.2](https://www.flecs.dev/flecs/) 공식 문서·예제·C/C++ API 레퍼런스를 기반으로 제작된 AI 코딩 에이전트용 **스킬 팩 및 Antigravity 플러그인**입니다.

Flecs v4.2를 단순 유틸리티 라이브러리가 아니라 애플리케이션/엔진의 코어(인메모리 DB + 스케줄러 + 모듈 시스템)로 설계·구현·감사할 때, LLM이 자주 범하는 v3 구식 관용구 혼용, 멀티스레드 Sync Point 누락, `DontFragment`/`Monitor` 충돌, `detect_changes()` 리셋 누락 등의 문제를 예방하도록 설계되었습니다.

---

## 포함된 스킬 (4종)

| 스킬 | 용도 | 주요 문서 및 도구 |
| :--- | :--- | :--- |
| `flecs-core-architect` | 모듈 경계(`components.*` / `systems.*`), 커스텀 파이프라인/페이즈, 20종 Component Traits, `ChildOf` vs `Parent` 계층, 프리팹/슬롯 설계 | [SKILL.md](./skills/flecs-core-architect/SKILL.md) · [traits-matrix.md](./skills/flecs-core-architect/references/traits-matrix.md) · [module-and-pipeline-patterns.md](./skills/flecs-core-architect/references/module-and-pipeline-patterns.md) · [core_module_template.md](./skills/flecs-core-architect/examples/core_module_template.md) |
| `flecs-queries-systems` | Cached/Uncached/Sparse 쿼리, FQL 질의식, `detect_changes()` 3원칙, `group_by`/`order_by`, 멀티스레드 Sync Point(`.write`), `.stage(it)`, 옵저버(`Monitor`/`Propagate`/`enqueue`) | [SKILL.md](./skills/flecs-queries-systems/SKILL.md) · [query-fql-cheatsheet.md](./skills/flecs-queries-systems/references/query-fql-cheatsheet.md) · [sync-points-and-observers.md](./skills/flecs-queries-systems/references/sync-points-and-observers.md) |
| `flecs-meta-script` | `flecs::meta` 등록 순서, `flecs::Entity` 멤버 명시, Opaque STL, `flecs::units`, JSON 직렬화, `.flecs` 스크립트 문법·반응형 템플릿·`async/await` 바인딩 | [SKILL.md](./skills/flecs-meta-script/SKILL.md) · [meta-and-json.md](./skills/flecs-meta-script/references/meta-and-json.md) · [flecs-script-grammar.md](./skills/flecs-meta-script/references/flecs-script-grammar.md) |
| `flecs-review-ops` | Flecs v4 안티패턴 정적 감사, `FLECS_*` CMake 빌드 플래그, REST/Explorer/Shell/Stats/Alerts 진단 | [SKILL.md](./skills/flecs-review-ops/SKILL.md) · [antipatterns-and-diagnostics.md](./skills/flecs-review-ops/references/antipatterns-and-diagnostics.md) · [build-flags-and-remote-api.md](./skills/flecs-review-ops/references/build-flags-and-remote-api.md) · [audit_flecs_usage.py](./skills/flecs-review-ops/scripts/audit_flecs_usage.py) |

---

## 디렉터리 구조

```text
flecs-agent-skills/
├── .gitignore
├── LICENSE
├── README.md
├── plugin.json
└── skills/
    ├── flecs-core-architect/
    │   ├── SKILL.md
    │   ├── examples/
    │   │   └── core_module_template.md
    │   └── references/
    │       ├── module-and-pipeline-patterns.md
    │       └── traits-matrix.md
    ├── flecs-meta-script/
    │   ├── SKILL.md
    │   └── references/
    │       ├── flecs-script-grammar.md
    │       └── meta-and-json.md
    ├── flecs-queries-systems/
    │   ├── SKILL.md
    │   └── references/
    │       ├── query-fql-cheatsheet.md
    │       └── sync-points-and-observers.md
    └── flecs-review-ops/
        ├── SKILL.md
        ├── references/
        │   ├── antipatterns-and-diagnostics.md
        │   └── build-flags-and-remote-api.md
        └── scripts/
            └── audit_flecs_usage.py
```

---

## 설치 방법

### 1. Antigravity 플러그인으로 설치

플러그인 디렉터리에 직접 클론하면 `plugin.json`과 4개 스킬이 자동 로드됩니다.

**macOS / Linux:**
```bash
git clone https://github.com/WackyGameStudio/flecs-agent-skills.git ~/.gemini/config/plugins/flecs-agent-skills
```

**Windows (PowerShell):**
```powershell
git clone https://github.com/WackyGameStudio/flecs-agent-skills.git "$env:USERPROFILE\.gemini\config\plugins\flecs-agent-skills"
```

### 2. Multi-Agent 프로젝트 로컬 / 전역 스킬로 설치 (`Codex`, `Claude Code`, `Cursor`, `OpenCode` 등)

임시로 클론한 뒤 `skills/*` 디렉터리를 사용하는 에이전트의 스킬 경로로 복사합니다.

- **프로젝트 로컬 (`.agents/skills/`)**:
  ```bash
  git clone https://github.com/WackyGameStudio/flecs-agent-skills.git /tmp/flecs-agent-skills
  mkdir -p .agents/skills
  cp -r /tmp/flecs-agent-skills/skills/* .agents/skills/
  ```
- **전역 스킬 경로**:
  - Codex / OpenCode 등: `~/.agents/skills/`
  - Claude Code: `~/.claude/skills/`

---

## 정적 감사 스크립트 (`audit_flecs_usage.py`)

`flecs-review-ops`에는 C/C++ 및 `.flecs` 소스에서 흔한 Flecs v4.x 실수를 빠르게 탐지하는 Python 3 정적 감사 스크립트([audit_flecs_usage.py](./skills/flecs-review-ops/scripts/audit_flecs_usage.py))가 포함되어 있습니다.

```bash
python skills/flecs-review-ops/scripts/audit_flecs_usage.py <target_dir_or_file>
```

### 탐지 규칙 요약

| 규칙 ID | 심각도 | 설명 |
| :--- | :---: | :--- |
| `mt-missing-write-wildcard` | `HIGH` | `.multi_threaded()` 시스템 내부에서 `.write(flecs::Wildcard)` 없이 `destruct()`/`ecs_delete()` 호출 |
| `mt-missing-write` | `HIGH` | `.multi_threaded()` 시스템 내부에서 `.write<T>()` 선언 없이 시그니처 외 컴포넌트 `add`/`remove`/`set`/`emplace` |
| `cached-query-in-callback` | `HIGH` | `.each()`/`.run()` 콜백 내부에서 `.cached()` 쿼리 또는 `ecs_query()` 반복 생성 |
| `monitor-mixed-events` | `HIGH` | `flecs::Monitor` 옵저버에 다른 `.event()` 호출 혼합 |
| `monitor-with-dont-fragment-check` | `MEDIUM` | 동일 파일 내 `Monitor`와 `DontFragment` 공존 시 조합 충돌 확인 요청 |
| `detect-changes-non-const` | `MEDIUM` | `detect_changes()` 쿼리에 `const` / `.in()` 누락(자기 오염 유발) |
| `v3-filter-api` | `MEDIUM` | v4에서 제거된 `filter_builder` / `ecs_filter(` 사용 |
| `v3-unset-event` | `MEDIUM` | v4에서 제거된 `EcsUnSet` 사용 (`OnRemove`로 대체) |
| `v3-union-trait` | `MEDIUM` | v4에서 `DontFragment + Exclusive`로 대체된 `flecs::Union` / `EcsUnion` 사용 |
| `v3-no-readonly` | `MEDIUM` | v4에서 `immediate()`로 변경된 `no_readonly()` 사용 |
| `v3-renamed-c-api` | `MEDIUM` | v4에서 제거/변경된 `ecs_get_fullpath` / `ecs_new_entity` 사용 |

---

## 예시 프롬프트

- `Flecs v4.2를 코어로 모듈·파이프라인·데이터 모델 아키텍처를 설계해줘`
- `멀티스레드 시스템과 detect_changes 쿼리의 Sync Point 안전성을 점검해줘`
- `flecs::meta 리플렉션과 .flecs 스크립트 템플릿을 작성해줘`
- `이 C++ Flecs 코드베이스를 audit_flecs_usage.py와 v4 안티패턴 기준으로 리뷰해줘`

---

## 라이선스

[MIT License](./LICENSE)
