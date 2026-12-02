# Flecs v4.2.0 안티패턴 및 디버깅 진단 가이드

## 1. 치명적 / 고빈도 안티패턴 13선

| # | 안티패턴 | 증상 / 위험 | 올바른 수정 |
| :-: | :--- | :--- | :--- |
| 1 | `.multi_threaded()` 내 미선언 `add`/`remove`/`set`/`destruct` | Merge Sync Point 누락, 후속 시스템과 데이터 경합 | 빌더에 `.write<T>()` / `.write<Enum>()` (삭제 시 `.write(flecs::Wildcard)`) 명시 |
| 2 | `frame_begin`/`frame_end` 없이 `run_pipeline()` + `multi_threaded()` | **워커 스레드에서 `it.delta_time() == 0`** (일부 엔티티만 이동) | `world.frame_begin(dt); world.run_pipeline(pip, dt); world.frame_end();` 또는 `set_pipeline` + `progress` |
| 3 | C++ `flecs::alerts::*` / `flecs::metrics::*`를 `import` 없이 사용 | **`INVALID_COMPONENT_SIZE` 또는 access violation 크래시** | 사용 전 반드시 `world.import<flecs::alerts>()` / `world.import<flecs::metrics>()` |
| 4 | `system_builder`에 `.add<Tag>()` 호출 | **C2039 컴파일 에러** (`add`는 `flecs::system` 멤버) | `.each(...)`/`.run(...)` 뒤에 `.add<Tag>()` 호출 |
| 5 | 시스템에서 컴포넌트 내부 `flecs::entity` 직접 변이 | `ECS_INVALID_WHILE_READONLY` (70) 에러 | 필드는 `flecs::entity_view` 권장, 변이는 `e.stage(it).destruct()` |
| 6 | 루프/시스템 내부에서 `.cached()` 쿼리 생성 | 프레임당 RAM 누수 + 극심한 성능 저하 | 사전 생성 후 `ctx`/람다 값 캡처로 재사용 (`q.destruct()`로 해제) |
| 7 | `detect_changes()` 쿼리에 `const` 누락 또는 리셋 미수행 | 매 프레임 `changed() == true` 오탐 | Reader는 `const T` (`[in]`) + 끝까지 순회해 리셋, Writer는 `run()`에서 `it.skip()` |
| 8 | `DontFragment` 컴포넌트에 `Monitor` 옵저버 사용 | **엔진/UI 반응이 전혀 발동하지 않음** | `Monitor`가 필요하면 일반/토글(`CanToggle`) 컴포넌트 사용 |
| 9 | 고빈도 상태 태그에 `DontFragment` / `CanToggle` 미적용 | 테이블 수 폭증(`ecs_table_histogram_get` 확인), 캐시 저하 | 고빈도 태그는 `DontFragment`, 값 유지 토글은 `CanToggle` |
| 10 | `OnAdd` 옵저버에서 `set()`으로 넣은 값 읽기 | `OnAdd` 시점에는 아직 `set` 값이 대입되지 않음 | 값 읽기는 `OnSet` 옵저버/훅 사용 |
| 11 | `Parent`와 `ChildOf`를 한 엔티티에 혼용 | `child_of()` 호출 시 `Parent` 자동 제거됨 | 한 엔티티엔 둘 중 하나만 선택; 혼합 씬은 `up`/`cascade` 쿼리 분리 |
| 12 | C `ECS_MOVE` 후 `src` 핸들 미초기화 | 아키타입 이동 후 `dtor` 호출 시 이중 해제 크래시 | `ECS_MOVE` 내 `src` 소유권 이전 후 `NULL`/0 초기화 |
| 13 | v3 습관 (1-based `field(it, T, 1)`, `Inherit` 기본 가정) | 필드 오프셋/타입 불일치, 프리팹 메모리 복사 폭증 | **0-based** 인덱스 사용, 공유 컴포넌트에 `(OnInstantiate, Inherit)` 명시 |

## 2. 주요 런타임 에러 코드 (`group__c__addons__log`)
- `ECS_INVALID_WHILE_READONLY (70)`: `progress()` 중 non-staged `world`에 직접 변이 시도 (`stage` 사용 필요).
- `ECS_LOCKED_STORAGE (71)`: 쿼리/옵저버 순회 중 잠긴 테이블에서 엔티티를 이동/삭제 시도 (`stage` 사용 필요).
- `ECS_INVALID_FROM_WORKER (72)`: 워커 스레드에서 허용되지 않는 월드 연산 호출.
- `ECS_CYCLE_DETECTED (13)`: `Acyclic` 관계에 사이클 생성.
- `ECS_COMPONENT_NOT_REGISTERED (25)`: `FLECS_CPP_NO_AUTO_REGISTRATION` 환경 등에서 미등록 컴포넌트 사용.
- `ECS_COLUMN_TYPE_MISMATCH (45)` / `ECS_COLUMN_INDEX_OUT_OF_RANGE (41)`: 0-based 필드 인덱스 또는 `Or` 병합 인덱스 오류.

## 3. 진단 툴링 스니펫
- **Sync Point 추적**: `flecs::log::set_level(1);` → 콘솔에 `schedule -> system ... -> merge -> ...` 출력.
- **테이블 단편화/메모리 점검**: `ecs_world_stats_get`, `ecs_table_histogram_get` (14개 버킷별 엔티티 수 분포), 주기적 `ecs_delete_empty_tables` 호출.
- **C++ `it.next()` 조기 종료**: `break` 직전 반드시 `it.fini()` 호출.
