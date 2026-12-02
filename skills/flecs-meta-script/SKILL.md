---
name: flecs-meta-script
description: >-
  Flecs v4.2.0에서 flecs::meta 리플렉션(ECS_STRUCT, ECS_ENUM, struct, enum, bitmask, opaque STL, units, member_ranges),
  JSON 직렬화/역직렬화(world_ser_deser, query_to_json), Flecs Script(.flecs) 씬/프리팹/템플릿/수학/비동기 스크립트를
  작성하거나 바인딩할 때 사용한다.
  Use when registering Flecs v4.2.0 reflection metadata, JSON serialization, units, or writing/binding .flecs scripts.
---

# Flecs Meta, JSON & Script (`Flecs v4.2.0`)

Flecs **`v4.2.0` 릴리스 태그** 기준의 데이터 중심 경계면(`flecs::meta`, `FLECS_JSON`, `FLECS_UNITS`, `FLECS_SCRIPT`)을 구현할 때 따르는 표준 절차이다. 미출시 `master` 전용 `.flecs` 문법(`value(T)`, `next_frame()`, `delay()`, 스크립트 `event`/`emit`, `T[]`)은 사용하지 않는다.

## 작업 절차

1. **리플렉션(`flecs::meta`) 스키마를 올바른 순서로 등록한다**
   - 중첩 구조체·열거형(`Point`, `Color`)은 그것을 멤버로 사용하는 상위 타입보다 **먼저** `world.component<Sub>()`(C: `ECS_META_COMPONENT`)로 등록한다.
   - `flecs::entity_t` 멤버는 `uint64_t`로 직렬화되지 않게 반드시 **`.member(flecs::Entity, "target")`** 를 사용한다.
   - 플랫폼 이식성이 필요하면 `.member(flecs::I32, ...)` / `.member(flecs::Uptr, ...)` 를 사용한다.
   - `std::string`, `std::vector<T>`, `std::optional<T>` 등은 `.opaque(...)` 어댑터로 매핑한다.
   - 단위(`flecs::units`)가 있으면 `world.import<flecs::units>()` 후 `.member<double, flecs::units::length::MilliMeters>(...)` 로 지정한다.
2. **JSON 직렬화 및 월드 스냅샷 경계를 설계한다**
   - 엔진/도메인 타입과 시스템을 `world.module<M>()`으로 캡슐화해 두면 `world.to_json()`이 모듈 스키마를 제외하고 엔티티 데이터만 직렬화한다.
   - 쿼리 결과 내보내기는 `q.iter().to_json(&desc)`를 사용한다.
3. **`v4.2.0` `.flecs` 스크립트 문법 및 반응형 템플릿 규칙을 지킨다**
   - 헤더 순서 고정: 파일 최상단에 `module` → `include` (`..`/절대경로 금지) → `using` 순으로 배치한다.
   - `@tree Parent` / `@tree ChildOf` 어노테이션은 **블록 내부가 아니라 엔티티/프리팹/템플릿 선언 바로 앞**에 적는다(prefab/template은 이미 기본이 `Parent`).
   - 다형성 템플릿 프로퍼티는 `v4.2.0` 문법인 **`prop facade: template Facade = BrickFacade`** 를 사용한다(`value(Facade)` 사용 금지).
   - 전체 대입(`Pos: {x: 10}`)은 미지정 필드를 초기화하고, 부분 대입(`Pos = {y: 30}`)은 기존 값을 유지한다(컴포넌트 부재 시 실패).
   - `template`에서 외부 입력은 `prop`, 내부 반응형 상태는 `mut`로 구분하며 `async { ... }` 블록 안에서는 `mut` 및 기존 컴포넌트 수정만 수행한다(`on.*` 입력 대기는 `using flecs.script` 및 `ECS_IMPORT(world, FlecsScriptInput)` 필요).

## 상세 레퍼런스

- `flecs::meta`, `ECS_STRUCT`/`ECS_ENUM`, `opaque`, `units`, `cursor`, `EcsTypeSerializer`, JSON API: [meta-and-json.md](./references/meta-and-json.md)
- `v4.2.0` `.flecs` 스크립트 문법, 템플릿, `async`/`try`/`catch`, C/C++ 바인딩: [flecs-script-grammar.md](./references/flecs-script-grammar.md)

## 검증 체크리스트

- [ ] 중첩 struct/enum이 상위 컴포넌트보다 먼저 등록되었는가?
- [ ] `entity_t` 멤버에 `flecs::Entity` 타입을 명시했는가?
- [ ] `.flecs`에서 `@tree`가 선언 앞에 위치하며, `master` 전용 문법(`value(T)`, `next_frame`, `delay`)을 쓰지 않았는가?
- [ ] Managed script 갱신(`ecs_script_update`) 오류 확인(`EcsScript::error`) 경로가 있는가?
