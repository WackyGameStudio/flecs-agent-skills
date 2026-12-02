# C11 (`ecs_*`) ↔ C++20 (`flecs::*`) API 대조표 (`Flecs v4.2.0`)

## 1. 핵심 API 교차 인덱스

| 기능 영역 | C11 API (`ecs_*` / `ECS_*`) | C++17/20 API (`flecs::*`) |
| :--- | :--- | :--- |
| **월드 생성/진행** | `ecs_init()`, `ecs_fini(w)`, `ecs_progress(w, dt)` | `flecs::world w;`, `w.progress(dt)` |
| **다중 파이프라인** | `ecs_frame_begin(w, dt)` / `ecs_run_pipeline(w, p, dt)` / `ecs_frame_end(w)` | `w.frame_begin(dt)` / `w.run_pipeline(p, dt)` / `w.frame_end()` |
| **엔티티 생성/삭제** | `ecs_new(w)`, `ecs_entity(w, {.name=...})`, `ecs_delete(w, e)`, `ecs_clear(w, e)` | `w.entity("name")`, `e.destruct()`, `e.clear()` |
| **생존 검사** | `ecs_is_alive(w, e)` (`0` 금지), `ecs_is_valid(w, e)` (`0` 허용) | `e.is_alive()`, `e.is_valid()` |
| **계층(`ChildOf`/`Parent`)** | `ecs_new_w_pair(w, EcsChildOf, p)`, `ecs_new_w_parent(w, p, name)` | `w.entity().child_of(p)`, `w.entity(flecs::Parent{p}, name)` |
| **컴포넌트 9대 연산** | `ecs_add`, `ecs_remove`, `ecs_get`, `ecs_get_mut`, `ecs_ensure`, `ecs_emplace`, `ecs_modified`, `ecs_set`, `ecs_set_id` | `add`, `remove`, `get`/`try_get`, `get_mut`/`try_get_mut`, `ensure`, `emplace`, `modified`, `set`, `assign` |
| **페어 연산** | `ecs_add_pair(w, e, R, T)`, `ecs_set_pair`, `ecs_set_pair_second`, `ecs_get_target` | `e.add<R>(T)`, `e.set<R, T>({})`, `e.target<R>()` |
| **쿼리 & 순회** | `ecs_query(w, {...})`, `ecs_query_iter`, `ecs_query_next`, `ecs_field(&it, T, 0)`, `ecs_query_fini` | `w.query_builder<...>().build()`, `q.each(...)` / `q.run(...)`, `it.field<T>(0)` |
| **시스템 & Sync** | `ecs_system(w, {...})`, `ecs_run`, `[out] T()` | `w.system<...>().kind(...).write<T>().each(...)` |
| **옵저버 & 이벤트** | `ecs_observer(w, {...})`, `ecs_emit`, `ecs_enqueue` | `w.observer<...>().event(...).each(...)`, `w.event<E>().id<C>().entity(e).emit()` |
| **스테이지** | `ecs_get_stage(w, idx)`, `ecs_merge(stage)` | `auto s = w.get_stage(0); e.stage(s)...; s.merge();` |
| **메타 & JSON** | `ecs_struct`, `ecs_enum`, `ECS_META_COMPONENT`, `ecs_entity_to_json` | `w.component<T>().member<>()`, `w.cursor<T>(&v)`, `e.to_json()` |
| **스크립트** | `ecs_script_run`, `ecs_script(w, {...})`, `ecs_script_update` | `w.script_run`, `w.script().code(...).run()`, `w.script_update` |

## 2. C API 메모리 소유권 4대 규칙 (`Manual`)
1. 입력 `const T*`: 애플리케이션이 소유권 유지
2. 입력 `T*`: 프레임워크로 소유권 이전
3. 반환 `const T*`: 프레임워크가 소유권 유지 (해제 금지, 예: `ecs_get_name`)
4. 반환 `T*`: 애플리케이션으로 소유권 이전 (**반드시 `ecs_os_free(ptr)`로 해제**, 예: `ecs_get_path`, `ecs_type_str`, `ecs_entity_to_json`)

## 3. C 전방 선언 패턴 (`fwd_declare_component`)
- `ECS_COMPONENT(w, T)`는 함수 로컬 변수만 선언하므로 다른 함수/TU에서 쓰면 `FLECS_ID...` 미정의 에러가 발생한다.
- **헤더**: `extern ECS_COMPONENT_DECLARE(Position);` / `extern ECS_DECLARE(MyTag);`
- **단일 `.c` 파일**: `ECS_COMPONENT_DECLARE(Position);` 정의 후 초기화 함수에서 `ECS_COMPONENT_DEFINE(world, Position);` (`ECS_TAG_DEFINE`).
