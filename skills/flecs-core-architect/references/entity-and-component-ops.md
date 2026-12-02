# 엔티티 수명 & 컴포넌트 9대 연산 (`Flecs v4.2.0`)

## 1. 컴포넌트 9대 기본 연산 (`EntitiesComponents.md`)

| 연산 | 미보유 시 | 보유 시 | `OnSet` 발동 | 실전 용도 및 주의사항 |
| :--- | :--- | :--- | :---: | :--- |
| **`add<T>()`** | 추가 (기본 생성자 필요) | no-op | X (`OnAdd`만) | 태그/관계 추가 표준 |
| **`remove<T>()`** | no-op | 제거 (`dtor` 호출) | X (`OnRemove`만) | 멱등함 |
| **`get<T>()`** | assert (실패) | `const T&` 반환 | X | 미보유 가능 시 **`try_get<T>()`** (`const T*`) 사용 |
| **`get_mut<T>()`** | assert (`try_get_mut`은 `nullptr`) | `T&` 반환 | X | v4에서는 추가하지 않음! 테이블 이동 없음 |
| **`ensure<T>()`** | 추가 후 `T&` 반환 | 기존 `T&` 반환 | X | `add` + `get_mut`. 값 수정 후 `modified<T>()` 필요 |
| **`emplace<T>(args...)`** | **미초기화 메모리에 직접 생성** | (미보유 전용) | X | 기본 생성자가 없는 타입 추가 시 필수 |
| **`modified<T>()`** | - | dirty 마킹 + 이벤트 | O | `ensure`/`get_mut` 수정 후 `OnSet`/change tracking 반영 |
| **`set<T>(val)`** | 추가 + 대입 + `OnSet` | 대입 + `OnSet` | O | `ensure` + `modified` (전달값 소유권 미취득) |
| **`assign<T>(val)`** | assert (미추가) | 기존 값 덮어쓰기 + `OnSet` | O | `get_mut` + `modified` |

## 2. 다중 접근 · 일괄 삽입 · `flecs::ref<T>`
- **다중 조회/쓰기 (`get_n`, `multi_set_get`)**:
  - `auto [p, m] = e.get_mut_n<Position, Mass>();` / `const auto [p, m] = e.get_n<Position, Mass>();` / `e.try_get_n<...>()`
  - `e.insert([](Position& p, Mass& m) { p = {1, 2}; m = {10}; });` (단일 테이블 이동으로 N개 동시 추가)
  - `bool ok = e.get([](const Position& p, const Mass& m) { ... });`
- **캐시된 컴포넌트 참조 (`flecs::ref<T>`)**:
  - `auto r = e.get_ref<Position>();` → `r.get()` / `r.try_get()` (테이블 이동 시에도 캐시를 갱신해 고속 조회; 단 수정 후 `modified()`는 자동 호출 안 됨).

## 3. 엔티티 수명 · 검증 · 비활성화 · 싱글턴
- **생존 검사**: `e.is_alive()` (`ecs_is_alive`)는 **`0` 전달 시 에러 발생** → 외부/네트워크/미초기화 ID는 **`e.is_valid()`** (`ecs_is_valid`, `0` 허용, `false` 반환) 사용.
- **초기화/비활성화**: `e.clear()` (ID 유지한 채 모든 컴포넌트 고속 제거), `e.disable()` / `e.enable()` / `e.enabled()` (`flecs::Disabled` 태그).
- **수동 ID/세대 복원**: `world.make_alive(id)`, `world.set_version(versioned_id)` (네트워크 ID 동기화용; 40억 이상 ID는 정상 generation 카운터).
- **컴포넌트 등록 해제**: `world.component<T>().destruct()` (해당 컴포넌트 엔티티 삭제).
- **복잡한 컴포넌트 데이터 (`DesignWithFlecs.md`)**: ECS 컴포넌트는 POD에 국한되지 않으며 `std::string`, `std::vector`, 커스텀 자료구조 등도 저장 가능하다(non-movable 타입은 `Sparse` 자동 적용; 단 핫/콜드 데이터는 작은 컴포넌트와 분리 권장).
- **엔티티 이름 & 표시명**: `ChildOf` 스코프 내 이름은 고유해야 하며(C `.` / C++ `::` 경로, `lookup` $O(1)$), 에디터·디버그용 비고유 표시명은 `e.set_doc_name(...)` (`FLECS_DOC`)을 사용한다.
- **컴포넌트 비활성화**: `flecs::CanToggle` trait 필수 → `e.disable<T>()` / `e.enable<T>()` / `e.enabled<T>()`.
- **싱글턴 (`flecs::Singleton`)**:
  ```cpp
  world.component<Gravity>().add(flecs::Singleton); // 자기 자신 ID에만 저장 허용
  world.set<Gravity>({9.81});
  const Gravity& g = world.get<Gravity>();
  ```
  - 쿼리/시스템에서 `<const Gravity>`를 넣으면 자동으로 `.src<Gravity>()`로 매칭됨(C `ecs_field`에서는 배열 `g[i]`가 아닌 단일 포인터 `g->value`로 접근!).
