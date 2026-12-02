---
name: flecs-core-architect
description: >-
  Flecs v4.2.0를 코어로 사용하는 C++/C 애플리케이션의 아키텍처 설계, 모듈 경계 분리, 파이프라인·페이즈·타이머 구성,
  엔티티/컴포넌트 9대 연산, 컴포넌트 트레이트(DontFragment, Sparse, Exclusive, OnInstantiate 등),
  관계(Pairs, Enum FSM), 계층(ChildOf vs Parent), 프리팹/슬롯 설계를 수행할 때 사용한다.
  Use when designing Flecs v4.2.0 core architectures, modules, pipelines, entity/component ops, traits, relationships, hierarchies, or prefabs.
---

# Flecs Core Architect (`Flecs v4.2.0`)

Flecs **`v4.2.0` 릴리스 태그**를 기준으로 애플리케이션의 코어(인메모리 DB + 스케줄러 + 모듈 시스템)를 설계·구현할 때 따르는 아키텍처 기준이다.

## 설계 워크플로우

1. **도메인 스키마와 모듈 경계 먼저 확정한다**
   - 거대한 `Transform` 대신 원자적 컴포넌트(`Position`, `Rotation`, `Scale`)로 쪼갠다.
   - `components.*`(순수 데이터)와 `systems.*`(구현 시스템) 모듈을 분리해 백엔드 교체가 가능하게 만든다.
   - 모든 컴포넌트·시스템·옵저버는 반드시 `world.module<M>()` (`ECS_MODULE`) 스코프 안에 배치한다(World teardown 5단계 안전성).
   - 모듈 순서 규칙: `world.import<B>()` **이전에** 등록한 시스템은 같은 Phase에서 `B`보다 먼저, **이후에** 등록한 시스템은 뒤에 실행된다.
2. **엔티티·컴포넌트 9대 연산과 수명을 정확히 구분한다**
   - `get_mut<T>()`는 미보유 시 assert (`try_get_mut<T>()`가 `nullptr` 반환; v4에서 추가 동작은 `ensure<T>()`로 분리됨). `emplace<T>(args...)`는 기본 생성자 없는 타입을 제자리 생성할 때 사용한다.
   - `ensure`/`get_mut`로 값을 바꿨다면 `modified<T>()`를 호출해야 `OnSet`/change detection이 동작한다.
   - 삭제 보호가 필요한 컴포넌트에는 `(OnDelete, Panic/Remove/Delete)`를 **명시**한다(공식 문서는 `Panic`을 기본값이라 기술하지만 `v4.2.0` C++ 등록 컴포넌트는 실제 `Remove`처럼 동작함).
3. **관계, 계층, 프리팹, Component Traits를 선택한다**
   - 상태 머신은 `uint8_t` 대신 `enum class` 관계(`e.add(State::Patrol)`)를 사용한다(자동 `Exclusive`).
   - 계층: 소수 부모+대량 자식 = `ChildOf` / 다수 부모+소규모 구조·프리팹·깊은 트리 = `flecs::Parent` (단일 엔티티에 혼용 금지).
   - 고빈도 태그는 `DontFragment`, 포인터 안정성은 `Sparse`, 프리팹 기본 `OnInstantiate`는 **`Copy`** (공유는 `Inherit` 명시).
   - 외부 네이티브 리소스 수명은 Observer가 아니라 `on_add`/`on_remove` Component Hook(또는 Type Hook)에 바인딩한다.
4. **다중 파이프라인·루프·타이머를 안전하게 구동한다**
   - `world.run_pipeline(pip, dt)`를 호출할 때는 **반드시 `world.frame_begin(dt)` / `world.frame_end()`로 감싸거나 `set_pipeline` + `progress(dt)`를 사용**한다(`frame_begin` 없이 `run_pipeline()`만 호출하면 `.multi_threaded()` 시스템의 워커 스레드에서 `it.delta_time() == 0`이 됨).
   - 커스텀 파이프라인 분류 태그를 시스템에 붙일 때는 `system_builder`가 아니라 `.each()`/`.run()` **이후** 반환된 `flecs::system`에 `.add<Tag>()`를 호출한다.

## 상세 레퍼런스 및 템플릿

- 엔티티 수명·9대 컴포넌트 연산·싱글턴·`get_n`·`flecs::ref`: [entity-and-component-ops.md](./references/entity-and-component-ops.md)
- 관계(Pair 데이터·조회 API·성능)·계층(DFS/Namespacing)·설계 신호: [relationships-and-hierarchies.md](./references/relationships-and-hierarchies.md)
- 내장 9 Phases·Tasks·Timers/TickSource·루프 통합·게임 메커니즘 패턴: [phases-and-loops.md](./references/phases-and-loops.md)
- 전체 20종 Trait 애드온·제약·조합표 (`v4.2.0` 헤더 검증): [traits-matrix.md](./references/traits-matrix.md)
- 모듈·다중 파이프라인·계층·프리팹/슬롯 패턴: [module-and-pipeline-patterns.md](./references/module-and-pipeline-patterns.md)
- 표준 모듈·파이프라인 스캐폴드 예제: [core_module_template.md](./examples/core_module_template.md)

## 검증 체크리스트

- [ ] 모든 컴포넌트·시스템·옵저버가 모듈 스코프(`module<M>()`) 아래에 등록되었는가?
- [ ] `run_pipeline()` 호출이 `frame_begin()`/`frame_end()` 안에 있는가?
- [ ] 시스템 태깅(`.add<Tag>()`)이 `.each()`/`.run()` 뒤에 위치하는가?
- [ ] v3 구식 관용구(`Union`, `Override` 기본 가정, 1-based index) 및 미출시 `master` 문법을 배제했는가?
