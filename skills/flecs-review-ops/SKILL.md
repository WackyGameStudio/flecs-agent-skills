---
name: flecs-review-ops
description: >-
  Flecs v4.2.0 코드베이스의 정적 리뷰 및 안티패턴 감사(멀티스레드 .write 누락, stored handle 변이,
  run_pipeline frame_begin 누락, detect_changes, v3/master 문법 혼입), C11↔C++20 API 대조,
  CMake FLECS_* 빌드 플래그, REST/Explorer/Shell/Stats/Metrics/Alerts 진단을 수행할 때 사용한다.
  Use when auditing or reviewing Flecs v4.2.0 codebases, checking C/C++ parity, configuring FLECS_* build flags, or setting up REST/Explorer/Shell/Stats/Alerts diagnostics.
---

# Flecs Code Review & Operations (`Flecs v4.2.0`)

Flecs **`v4.2.0` 릴리스 태그** 코드베이스에서 스레드 안전성 버그·성능 저하·v3/`master` 혼용 오류를 감사하고, C/C++ API 대응 및 관측성(REST/Explorer/Shell/Stats/Alerts)을 구성하는 워크플로우다.

## 코드 리뷰 및 진단 절차

1. **자동 정적 감사 스크립트를 먼저 실행한다**
   - 대상 C/C++/`.flecs` 디렉터리에 대해 [audit_flecs_usage.py](./scripts/audit_flecs_usage.py)를 실행한다:
     ```bash
     python "%USERPROFILE%\.gemini\config\plugins\flecs-agent-skills\skills\flecs-review-ops\scripts\audit_flecs_usage.py" <target_dir>
     python "%USERPROFILE%\.gemini\config\plugins\flecs-agent-skills\skills\flecs-review-ops\scripts\audit_flecs_usage.py" <target_dir> --json --fail-on HIGH
     ```
   - 탐지된 후보 지점마다 실제 시스템 빌더 체인과 컴포넌트 정의를 읽어 검증한다.
2. **핵심 Flecs v4.2.0 안티패턴을 점검한다**
   - `.multi_threaded()` 시스템 내부의 미선언 `.add`/`.remove`/`.set`/`.destruct` (`.write<T>()`, enum 관계 `.write<Enum>()`, 또는 `.write(flecs::Wildcard)` 필수).
   - 커스텀 파이프라인을 `run_pipeline()`으로 실행할 때 `frame_begin()`/`frame_end()` 누락 여부(누락 시 MT 시스템 워커 스레드에서 `it.delta_time() == 0`).
   - 시스템 콜백 내 컴포넌트 멤버 엔티티 핸들(`h.target`)을 `.stage(it)` 없이 직접 변이하는지 여부.
   - `flecs::alerts::*` / `flecs::metrics::*` 사용 전 `world.import<flecs::alerts>()` / `world.import<flecs::metrics>()` 호출 여부(누락 시 access violation).
   - `.each()`/`.run()` 콜백 내 `.cached()` 쿼리 반복 생성, `detect_changes` non-const 오용, `DontFragment` + `Monitor` 조합, C `ECS_MOVE` 내 `src` 핸들 미초기화.
   - `.flecs` 스크립트 내 `@tree` 위치 오류(선언 앞 배치 필수) 및 `master` 전용 문법(`prop x: value(...)`, `next_frame()`, `delay()`) 혼입 여부.
3. **관측성 및 빌드 구성을 확인한다**
   - 멀티월드(서버+클라이언트) 사용 시 `FLECS_MULTI_WORLD` 정의 및 `Entity Ranges` 분리 여부를 확인한다.
   - Merge Sync Point 확인은 `flecs::log::set_level(1)`을 사용한다.
   - REST 노출 시 `world.import<flecs::stats>(); world.set<flecs::Rest>({});` 설정 및 프로덕션 빌드에서 `.readonly = true` 정책을 확인한다.

## 상세 레퍼런스

- Flecs v4.2.0 안티패턴, v3 오용, 에러 코드 & 성능 진단표: [antipatterns-and-diagnostics.md](./references/antipatterns-and-diagnostics.md)
- `FLECS_*` 빌드 플래그, REST API, Flecs Shell, Stats/Metrics/Alerts 가이드: [build-flags-and-remote-api.md](./references/build-flags-and-remote-api.md)
- C11 (`ecs_*`) ↔ C++20 (`flecs::*`) API 대응표 및 C 메모리/전방 선언 규칙: [c-api-cheatsheet.md](./references/c-api-cheatsheet.md)

## 검증 기준

- [ ] 정적 감사 스크립트가 보고한 모든 HIGH/MEDIUM 항목을 코드 레벨에서 확인했는가?
- [ ] REST/Remote API 노출 시 보안 모드(`readonly`) 및 포트(`27750`) 정책이 적절한가?
- [ ] 변경 후 프로젝트 빌드 및 관련 테스트 스위트가 통과하는가?
