# Flecs Agent Skills (`v0.2.1`)

> **지원 대상 버전**: **Flecs `v4.2.0` 릴리스 태그 엄격 준수** (미출시 `master` 전용 문법/기능 배제; 향후 Flecs 릴리스 태그 업데이트에 맞춰 분석 후 개정)

[Flecs v4.2.0](https://github.com/SanderMertens/flecs/tree/v4.2.0) 공식 문서·예제·C/C++ 헤더 소스를 기반으로 제작 및 컴파일/런타임 검증을 거친 AI 코딩 에이전트용 **스킬 팩 및 Antigravity 플러그인**입니다.

Flecs를 단순 유틸리티 라이브러리가 아니라 애플리케이션/엔진의 코어(인메모리 DB + 스케줄러 + 모듈 시스템)로 설계·구현·감사할 때, LLM이 자주 범하는 v3 구식 관용구 혼용, v4 엔티티 9대 연산 오용, 멀티스레드 Sync Point 누락, `run_pipeline()` 단독 호출 시 워커 스레드 `delta_time() == 0` 문제, `DontFragment`/`Monitor` 충돌, `master` 전용 `.flecs` 문법 혼입 등을 예방하도록 설계되었습니다.

---

## 포함된 스킬 (4종)

| 스킬 | 용도 | 주요 문서 및 도구 |
| :--- | :--- | :--- |
| `flecs-core-architect` | 모듈 경계(`components.*`/`systems.*`), 커스텀 파이프라인/페이즈·타이머·태스크, 9대 컴포넌트 연산, 관계(Pair 데이터·조회 API)·20종 Traits, `ChildOf` vs `Parent` 계층, 프리팹/슬롯, 게임 메커니즘 패턴 | [SKILL.md](./skills/flecs-core-architect/SKILL.md) · [entity-and-component-ops.md](./skills/flecs-core-architect/references/entity-and-component-ops.md) · [relationships-and-hierarchies.md](./skills/flecs-core-architect/references/relationships-and-hierarchies.md) · [phases-and-loops.md](./skills/flecs-core-architect/references/phases-and-loops.md) · [traits-matrix.md](./skills/flecs-core-architect/references/traits-matrix.md) · [module-and-pipeline-patterns.md](./skills/flecs-core-architect/references/module-and-pipeline-patterns.md) · [core_module_template.md](./skills/flecs-core-architect/examples/core_module_template.md) |
| `flecs-queries-systems` | Cached/Uncached/Sparse 쿼리, `query_flags`, FQL 문법, `detect_changes` writer/reader 분리, `group_by`/`order_by`, 멀티스레딩 Sync Point, 옵저버(`Monitor`/`Propagate`/`Forwarding`/`yield_existing`/`enqueue`) | [SKILL.md](./skills/flecs-queries-systems/SKILL.md) · [query-fql-cheatsheet.md](./skills/flecs-queries-systems/references/query-fql-cheatsheet.md) · [sync-points-and-observers.md](./skills/flecs-queries-systems/references/sync-points-and-observers.md) |
| `flecs-meta-script` | `flecs::meta` 리플렉션(`ECS_STRUCT`/`ECS_ENUM`, nested 순서, Opaque STL, Units), JSON 직렬화, `v4.2.0` `.flecs` 스크립트 문법(`@tree`, `prop x: template T`, `async`, C/C++ 바인딩) | [SKILL.md](./skills/flecs-meta-script/SKILL.md) · [meta-and-json.md](./skills/flecs-meta-script/references/meta-and-json.md) · [flecs-script-grammar.md](./skills/flecs-meta-script/references/flecs-script-grammar.md) |
| `flecs-review-ops` | Flecs v4.2.0 정적 감사(`scripts/audit_flecs_usage.py`), C11↔C++20 API 대응표, `FLECS_*` 빌드 플래그, REST/Explorer/Shell/Stats/Metrics/Alerts 진단 | [SKILL.md](./skills/flecs-review-ops/SKILL.md) · [antipatterns-and-diagnostics.md](./skills/flecs-review-ops/references/antipatterns-and-diagnostics.md) · [build-flags-and-remote-api.md](./skills/flecs-review-ops/references/build-flags-and-remote-api.md) · [c-api-cheatsheet.md](./skills/flecs-review-ops/references/c-api-cheatsheet.md) · [audit_flecs_usage.py](./skills/flecs-review-ops/scripts/audit_flecs_usage.py) |

---

## 디렉터리 구조

```text
flecs-agent-skills/
├── .github/
│   └── workflows/
│       └── ci.yml
├── .gitignore
├── CHANGELOG.md
├── LICENSE
├── README.md
├── plugin.json
├── skills/
│   ├── flecs-core-architect/
│   │   ├── SKILL.md
│   │   ├── examples/
│   │   │   └── core_module_template.md
│   │   └── references/
│   │       ├── entity-and-component-ops.md
│   │       ├── module-and-pipeline-patterns.md
│   │       ├── phases-and-loops.md
│   │       ├── relationships-and-hierarchies.md
│   │       └── traits-matrix.md
│   ├── flecs-meta-script/
│   │   ├── SKILL.md
│   │   └── references/
│   │       ├── flecs-script-grammar.md
│   │       └── meta-and-json.md
│   ├── flecs-queries-systems/
│   │   ├── SKILL.md
│   │   └── references/
│   │       ├── query-fql-cheatsheet.md
│   │       └── sync-points-and-observers.md
│   └── flecs-review-ops/
│       ├── SKILL.md
│       ├── references/
│       │   ├── antipatterns-and-diagnostics.md
│       │   ├── build-flags-and-remote-api.md
│       │   └── c-api-cheatsheet.md
│       └── scripts/
│           └── audit_flecs_usage.py
└── tests/
    ├── test_audit_script.py
    └── snippet_check/
        ├── CMakeLists.txt
        └── snippets.cpp
```

---

## 설치 방법

### 1. Antigravity 플러그인으로 설치

플러그인 디렉터리에 직접 클론하면 `plugin.json`과 4개 스킬이 자동 로드됩니다. (구 버전 `flecs-core`가 설치되어 있다면 중복 충돌 방지를 위해 먼저 제거하세요.)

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

`flecs-review-ops`에는 C/C++ 및 `.flecs` 소스에서 흔한 Flecs v4.x 실수를 탐지하는 Python 3 정적 감사 스크립트([audit_flecs_usage.py](./skills/flecs-review-ops/scripts/audit_flecs_usage.py))가 포함되어 있습니다.

```bash
python skills/flecs-review-ops/scripts/audit_flecs_usage.py <target_dir_or_file>
python skills/flecs-review-ops/scripts/audit_flecs_usage.py <target_dir> --json --fail-on HIGH
```

### 탐지 규칙 요약

| 규칙 ID | 심각도 | 설명 |
| :--- | :---: | :--- |
| `mt-missing-write-wildcard` | `HIGH` | `.multi_threaded()` 시스템 내부에서 `.write(flecs::Wildcard)` 없이 `destruct()`/`ecs_delete()` 호출 |
| `mt-missing-write` | `HIGH` | `.multi_threaded()` 시스템 내부에서 `.write<T>()` 선언 없이 시그니처 외 컴포넌트 `add`/`remove`/`set`/`emplace` (중첩 템플릿 지원) |
| `mt-missing-write-enum` | `HIGH` | `.multi_threaded()` 시스템 내부에서 `.write<Enum>()` 선언 없이 `e.add(Enum::Val)` 등 비템플릿 enum 관계 변경 |
| `stored-handle-without-stage` | `HIGH` | 시스템 콜백 내 컴포넌트 멤버 엔티티 핸들(`h.target`)을 `.stage(it)` 없이 직접 변이 |
| `cached-query-in-callback` | `HIGH` | `.each()`/`.run()` 콜백 내부에서 `.cached()` 쿼리 또는 캐시 옵션이 켜진 `ecs_query()` 반복 생성 |
| `monitor-mixed-events` | `HIGH` | `flecs::Monitor` 옵저버에 다른 `.event()` 호출 혼합 |
| `script-header-order` | `HIGH` | `.flecs` 파일에서 `module` → `include` → `using` 헤더 순서 위반 또는 본문 뒤 배치 |
| `script-include-path` | `HIGH` | `.flecs` `include`에 `..` 또는 절대경로 사용 |
| `script-tree-inside-block` | `HIGH` | `.flecs` `@tree Parent`/`ChildOf`가 엔티티/템플릿 선언 앞이 아닌 블록 내부에 잘못 배치됨 |
| `script-master-only-syntax` | `HIGH` | Flecs `v4.2.0`에서 파싱 불가한 미출시 `master` 문법(`prop x: value(...)`, `await next_frame()`, `await delay()`) 사용 |
| `run-pipeline-without-frame-begin` | `MEDIUM` | 같은 파일 내 `frame_begin`/`ecs_frame_begin` 없이 `run_pipeline()` 호출(MT 시스템 워커 스레드 `delta_time() == 0` 주의) |
| `monitor-with-dont-fragment-check` | `MEDIUM` | 동일 파일 내 `Monitor`와 `DontFragment` 공존 시 조합 충돌 확인 요청 |
| `detect-changes-non-const` | `MEDIUM` | `detect_changes()` 쿼리에 `const` / `.in()` 누락(자기 오염 유발) |
| `v3-filter-api` | `MEDIUM` | v4에서 제거된 `filter_builder` / `ecs_filter(` 사용 |
| `v3-unset-event` | `MEDIUM` | v4에서 제거된 `EcsUnSet` 사용 (`OnRemove`로 대체) |
| `v3-union-trait` | `MEDIUM` | v4에서 `DontFragment + Exclusive`로 대체된 `flecs::Union` / `EcsUnion` 사용 |
| `v3-no-readonly` | `MEDIUM` | v4에서 `immediate()`로 변경된 `no_readonly()` 사용 |
| `v3-iter-callback` | `MEDIUM` | v4에서 `.run()`으로 대체된 v3 `.iter([](flecs::iter&, T*){})` 사용 |
| `v3-set-override` | `MEDIUM` | v4에서 `auto_override`/`set_auto_override`로 변경된 `.set_override`/`ecs_override` 사용 |
| `v3-renamed-c-api` | `MEDIUM` | v4에서 제거/변경된 `ecs_get_fullpath` / `ecs_new_entity` 사용 |

---

## 검증 및 테스트

- **Python 단위/무결성 테스트**: `python -m unittest discover -s tests -v`
- **C++20 / `.flecs` 스니펫 빌드·실행 테스트**: `tests/snippet_check/` (CMake + Flecs `v4.2.0`)
- **CI**: GitHub Actions([ci.yml](./.github/workflows/ci.yml))에서 push/PR마다 Python 테스트와 C++20/Flecs `v4.2.0` 스니펫 빌드를 자동 검증합니다.

---

## 출처 (Attribution)

이 스킬 팩의 API 사양·예제·설계 지침은 Sander Mertens의 [Flecs](https://github.com/SanderMertens/flecs) (`v4.2.0`, [MIT License](https://github.com/SanderMertens/flecs/blob/v4.2.0/LICENSE)) 공식 문서 및 소스를 기반으로 작성되었습니다.

---

## 라이선스

[MIT License](./LICENSE)
