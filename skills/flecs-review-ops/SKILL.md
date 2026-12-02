---
name: flecs-review-ops
description: >-
  Flecs v4.2 코드베이스의 정적 리뷰 및 안티패턴 감사(멀티스레드 .write 누락, 테이블 단편화,
  detect_changes 리셋 누락, v3 구식 API, 훅 누수), CMake FLECS_* 빌드 플래그 구성,
  REST/Explorer/Shell/Stats/Metrics/Alerts/Logging 진단을 수행할 때 사용한다.
  Use when auditing or reviewing Flecs codebases, configuring FLECS_* build flags, or setting up REST/Explorer/Stats/Alerts diagnostics.
---

# Flecs Code Review & Operations

Flecs `v4.2` 코드베이스에서 흔히 발생하는 스레드 안전성 버그·성능 저하·v3 혼용 오류를 감사하고, 빌드 플래그 및 관측성(REST/Explorer/Stats/Alerts/Shell)을 구성하는 워크플로우다.

## 코드 리뷰 및 진단 절차

1. **자동 정적 감사 스크립트를 먼저 실행한다**
   - 대상 소스 디렉터리에 대해 [audit_flecs_usage.py](./scripts/audit_flecs_usage.py)를 실행한다:
     ```bash
     python <skill-dir>/scripts/audit_flecs_usage.py <target_dir>
     # Antigravity (Windows) 기본 경로:
     # python "%USERPROFILE%\.gemini\config\plugins\flecs-agent-skills\skills\flecs-review-ops\scripts\audit_flecs_usage.py" <target_dir>
     ```
   - 탐지된 후보 지점마다 실제 시스템 빌더 체인과 컴포넌트 정의를 읽어 오탐 여부를 검증한다.
2. **핵심 Flecs v4 안티패턴 7가지를 점검한다**
   - `.multi_threaded()` 시스템 내부의 미선언 `.add`/`.remove`/`.set`/`.destruct` (`.write<T>()` 또는 `.write(flecs::Wildcard)` 필수).
   - 고빈도 토글 상태 태그에 `DontFragment` 또는 `CanToggle` 누락(테이블 단편화 유발), 또는 `DontFragment` 컴포넌트에 `Monitor` 옵저버 결합.
   - `detect_changes()` 감시 쿼리가 non-const(`inout`)로 선언되었거나 루프 끝 dirty 리셋이 누락됨.
   - `each`/`run`/메인 루프 내부에서 `query_builder().cached().build()` 반복 생성.
   - 컴포넌트 내부 `flecs::entity` 멤버를 시스템에서 `.stage(it)` 없이 직접 `.destruct()`/`.add()` 호출.
   - 리소스 관리용 `ECS_MOVE` C 훅에서 `src` 핸들을 `NULL`/invalid로 비우지 않아 이중 해제 발생.
   - `Exclusive`를 데이터 컴포넌트(크기 > 0)에 단독 적용하거나, v4 기본 `OnInstantiate=Copy`를 `Inherit`로 착각.
3. **관측성 및 빌드 구성을 확인한다**
   - 멀티월드(서버+클라이언트) 사용 시 `FLECS_MULTI_WORLD` 정의 및 `Entity Ranges` 분리 여부를 확인한다.
   - 스케줄러의 Merge Sync Point 확인이 필요하면 `flecs::log::set_level(1)`을 켜고 실행 로그를 확인한다.
   - Explorer/REST 연결 시 `world.import<flecs::stats>(); world.set<flecs::Rest>({});` 설정 및 프로덕션 빌드에서 `.readonly = true` 또는 비활성화를 확인한다.

## 상세 레퍼런스

- Flecs v4 안티패턴, v3 오용, 에러 코드 & 성능 진단표: [antipatterns-and-diagnostics.md](./references/antipatterns-and-diagnostics.md)
- `FLECS_*` 빌드 플래그, REST API, Shell, Stats/Metrics/Alerts 가이드: [build-flags-and-remote-api.md](./references/build-flags-and-remote-api.md)

## 검증 기준

- [ ] 정적 감사 스크립트가 보고한 모든 HIGH/MEDIUM 항목을 코드 레벨에서 확인했는가?
- [ ] REST/Remote API 노출 시 보안 모드(`readonly`) 및 포트(`27750`) 정책이 적절한가?
- [ ] 변경 후 프로젝트 빌드 및 관련 테스트 스위트가 통과하는가?
