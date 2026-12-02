---
name: flecs-core-architect
description: >-
  Flecs v4.2를 코어로 사용하는 C++/C 애플리케이션의 아키텍처 설계, 모듈 경계 분리, 파이프라인·페이즈 구성,
  컴포넌트 트레이트(DontFragment, Sparse, Exclusive, OnInstantiate 등), 관계(Pairs, Enum FSM),
  계층(ChildOf vs Parent), 프리팹/슬롯 설계를 수행할 때 사용한다.
  Use when designing Flecs-core architectures, modules, pipelines, component traits, relationships, hierarchies, or prefabs.
---

# Flecs Core Architect

Flecs `v4.2`를 단순 라이브러리가 아닌 애플리케이션의 코어(인메모리 DB + 스케줄러 + 모듈 시스템)로 설계·구현할 때 따르는 아키텍처 기준이다.

## 설계 워크플로우

1. **도메인 스키마와 모듈 경계 먼저 확정한다**
   - 큰 `Transform` 대신 원자적 컴포넌트(`Position`, `Rotation`, `Scale`)로 쪼갠다.
   - `components.*` (순수 데이터)와 `systems.*` (구현 시스템) 모듈을 분리해 기능 교체가 가능하게 만든다.
   - 모든 컴포넌트·시스템·옵저버는 반드시 `world.module<M>()` (`ECS_MODULE`) 스코프 안에 배치한다(World teardown 5단계 안전성 보장).
   - 모듈 의존 순서 규칙: `world.import<B>()` **이전에** 등록한 시스템은 같은 Phase에서 `B`보다 먼저, **이후에** 등록한 시스템은 뒤에 실행된다.
2. **관계와 Enum으로 상태·소유·계층을 모델링한다**
   - `uint8_t state` + `if/switch` 대신 `enum class` 관계(`e.add(State::Patrol)`)를 사용해 아키타입으로 상태를 분리한다(자동 `Exclusive`).
   - 컨테이너/소유권(`ContainedBy`, `OwnedBy`, `ActiveScene`)은 `flecs::Exclusive` + 필요 시 `OnDeleteTarget` (`Delete`/`Remove`/`Panic`)를 지정한다.
   - 계층 선택: 소수 부모 + 대량 자식 = `ChildOf` / 다수 부모 + 소규모 구조·프리팹·깊은 트리 = `flecs::Parent` (non-fragmenting). 동일 엔티티에 `ChildOf`와 `Parent`를 혼용하지 않는다.
3. **Component Traits와 수명 훅을 정확히 고른다**
   - 고빈도 토글/핸들 태그에는 반드시 `flecs::DontFragment` (단, `Monitor` 옵저버/`Or`/`Optional` 제약 확인).
   - 포인터 주소 안정성/non-movable C++ 타입은 `flecs::Sparse` (C++ non-movable은 자동 적용).
   - v4에서 프리팹 기본 `OnInstantiate`는 **`Copy`** 다. 메시/스탯 공유가 필요할 때만 `(OnInstantiate, Inherit)` 를 붙인다.
   - 외부 네이티브 리소스(물리 바디 등) 수명은 Observer가 아니라 `on_add`/`on_remove` Component Hook(또는 `Rule of 5` Type Hook)에 바인딩한다.
4. **다중 루프가 필요하면 커스텀 Phase / Pipeline을 분리한다**
   - 고정 물리(`FixedSim`), 리와인드(`Rewind`), 렌더(`Render`)처럼 주기가 다르면 `flecs::Phase` + `DependsOn` 체인으로 커스텀 파이프라인을 만들고 `frame_begin` → `run_pipeline` → `frame_end`로 구동한다.
   - `DependsOn` 없이 태그로만 파이프라인 필터링을 하려면 `.kind(0)` 후 `.add(MyPipelineTag)`를 직접 호출한다.

## 상세 레퍼런스 및 템플릿

- 전체 20종 Trait 제약·조합표: [traits-matrix.md](./references/traits-matrix.md)
- 모듈·다중 파이프라인·프리팹 슬롯·계층 최적화 패턴: [module-and-pipeline-patterns.md](./references/module-and-pipeline-patterns.md)
- 표준 모듈·파이프라인 스캐폴드 예제: [core_module_template.md](./examples/core_module_template.md)

## 검증 체크리스트

- [ ] 모든 컴포넌트·시스템·옵저버가 모듈 스코프(`module<M>()`) 아래에 등록되었는가?
- [ ] 빈번히 변하는 태그에 `DontFragment`가 적용되었고 `Monitor` 옵저버와 충돌하지 않는가?
- [ ] v3 구식 관용구(`Union`, `Override` 기본 가정, 1-based index)를 쓰지 않았는가?
- [ ] `ChildOf`와 `Parent` 계층이 혼재할 때 `up`/`cascade` 쿼리를 분리했는가?
