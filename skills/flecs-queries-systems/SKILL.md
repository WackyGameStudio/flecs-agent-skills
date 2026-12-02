---
name: flecs-queries-systems
description: >-
  Flecs v4.2.0에서 쿼리(Cached/Uncached/Sparse), query_flags, FQL 질의식, change tracking(detect_changes),
  group_by/order_by, 멀티스레드 시스템, Sync Point(.write/.read), Stage/Defer,
  옵저버(Monitor, Propagate, Forwarding, yield_existing, Custom/Entity Event, enqueue)를 작성·최적화할 때 사용한다.
  Use when writing or optimizing Flecs v4.2.0 queries, FQL expressions, systems, multithreading sync points, or observers.
---

# Flecs Queries, Systems & Observers (`Flecs v4.2.0`)

Flecs **`v4.2.0` 릴리스 태그** 기준으로 데이터 접근·순회·병렬화·이벤트 반응 코드를 안전하고 고성능으로 작성하기 위한 실무 지침이다.

## 작성 절차 및 핵심 규칙

1. **쿼리 생성 및 캐싱 수명주기 준수**
   - 프레임마다 반복 순회하는 쿼리는 `.cached()`(또는 시스템/명명 쿼리)로 사전 생성해 재사용하고, **시스템/루프 내부에서 캐시 쿼리를 반복 생성·파괴하지 않는다**(단, uncached `world.query<...>()` / `ecs_query()`는 시스템 내 ad-hoc 사용 가능).
   - 읽기 전용 컴포넌트는 반드시 `const T` (`.in()`)로 선언해 Change Detection 오작동 및 불필요한 Sync Point를 줄인다.
   - `while (it.next())`를 중간에 `break`할 때는 반드시 `it.fini()` (C: `ecs_iter_fini(&it)`)를 호출한다.
   - 일반 `q.each()` 순회 중 엔티티를 삭제·변이하면 `ECS_LOCKED_STORAGE`가 발생하므로 `auto stage = world.get_stage(0); q.iter(stage).each(...); stage.merge();`를 사용한다.
2. **Change Tracking (`detect_changes`) 역할 분리 3원칙**
   - **Reader(감시 쿼리)**: 반드시 `const T` (`[in]`) + `.detect_changes()`로 선언하고, `if (q_watch.changed())`가 참일 때 **끝까지 순회**해 `it.changed()`로 변경 테이블만 처리하며 dirty 카운터를 리셋한다(`it.skip()`은 reader가 아니라 writer용!).
   - **Writer**: `inout`/`out` term을 가진 `run()` 콜백에서 실제로 수정하지 않은 테이블에 대해 `it.skip()`을 호출해 dirty 증가를 막는다.
3. **시스템 내 구조 변경, 파이프라인 & 멀티스레드 Sync Point 안전성 확보**
   - `.multi_threaded()` 시스템 내부에서 시그니처에 없는 컴포넌트를 `add`/`remove`/`set`하거나 엔티티를 `destruct()`할 때는 **반드시 빌더에 `.write<T>()` 또는 `.write(flecs::Wildcard)`를 선언**한다.
   - 커스텀 파이프라인을 `world.run_pipeline(pip, dt)`로 실행할 때는 **반드시 `world.frame_begin(dt)` / `world.frame_end()`로 감싸야** `.multi_threaded()` 시스템 워커 스레드에서 `it.delta_time()`이 0이 되지 않는다(또는 `set_pipeline` + `progress(dt)` 사용).
   - 컴포넌트에 저장된 엔티티 핸들(`flecs::entity_view` 권장)을 시스템 안에서 변이할 때는 `target.destruct()` 대신 **`target.stage(it).destruct()`** 를 호출한다.
   - `.interval()` 시스템에서 경과 시간은 `it.delta_time()`이 아니라 **`it.delta_system_time()`** 을 사용한다.
4. **옵저버(`Monitor` / `Propagate` / `yield_existing` / `enqueue`) 정확히 사용하기**
   - `flecs::Monitor`는 쿼리 진입(`OnAdd`)과 이탈(`OnRemove`) 시 1회씩만 발동하며 다른 이벤트와 혼합할 수 없다. **`DontFragment` 컴포넌트에서는 동작하지 않는다.**
   - `yield_existing()`: `OnAdd`/`OnSet`에서는 **생성 시** 기존 매칭 엔티티에 발동하고, `OnRemove`에서는 생성 시가 아니라 **옵저버 삭제 시** 발동한다.
   - `OnAdd` 시점에는 아직 `set()` 값이 들어있지 않다(값이 필요하면 `OnSet` 사용).
   - 옵저버 콜백 안에서 컴포넌트를 직접 변이하지 않는다. 스테이지 잠금 중 이벤트 발행은 `stage.enqueue()`를 사용한다.

## 상세 레퍼런스

- 쿼리 캐싱·`query_flags`·연산자·Traversal·변수·`group_by`/`order_by`·FQL 치트시트: [query-fql-cheatsheet.md](./references/query-fql-cheatsheet.md)
- Sync Point·`detect_changes`·Observer(`Monitor`/`Propagate`/`Forwarding`/`yield_existing`) 패턴: [sync-points-and-observers.md](./references/sync-points-and-observers.md)

## 검증 체크리스트

- [ ] 모든 Field 인덱스가 v4 기준 **0-based** 인가? (`Or` 체인이 단일 필드로 병합되는 점 반영 포함)
- [ ] `.multi_threaded()` 시스템 내부의 모든 `add`/`remove`/`set`/`destruct`에 `.write<T>()` 또는 `.write(flecs::Wildcard)`가 선언되었는가?
- [ ] `run_pipeline()` 호출이 `frame_begin()`/`frame_end()` 안에 있는가?
- [ ] `detect_changes()`에서 writer(`run`+`skip`)와 reader(`const`+`it.changed()`)가 올바르게 분리되었는가?
