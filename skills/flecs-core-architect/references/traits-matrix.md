# Flecs v4.2 Component Traits & Hooks 제약 매트릭스

## 1. Component Traits (20종 핵심 요약)

| Trait | 애드온 | 핵심 동작 | 반드시 지켜야 할 제약 / 함정 |
| :--- | :---: | :--- | :--- |
| `DontFragment` | Core | 테이블 미분할 + 희소 저장 | `type()` 미표시, **`Monitor` 옵저버 미동작**, `Or`/`Optional`/`*From`/상속/전이 미지원. C++ compile-time: `static constexpr bool dont_fragment = true;` |
| `Sparse` | Core | 테이블 외부 저장 (포인터 안정성) | add/remove 시 테이블 이동(단편화)은 발생. non-movable 타입 자동 적용 |
| `CanToggle` | Core | 비트셋 기반 `enable<T>()`/`disable<T>()` | v4 토글 필수. 모든 쿼리에 미세 오버헤드 추가. 토글만으로 컴포넌트 추가 안 됨 |
| `Exclusive` | Constraint | 관계 타겟 1개 제한(교체) | 데이터 컴포넌트 단독 사용 불가. C++ `enum`은 자동 `Exclusive` |
| `Singleton` | Constraint | 자기 자신 ID에만 인스턴스 1개 | 타 엔티티 추가 시 **Panic**. 쿼리 시 자동 `.src<T>()` 매칭 |
| `OnInstantiate` | Prefab | `Copy`(기본) / `Inherit` / `DontInherit` | `DontInherit`은 수동 override도 차단. C++: `static constexpr auto on_instantiate = flecs::on_instantiate::inherit;` |
| `OnDelete` / `OnDeleteTarget` | Core | `Remove`(기본) / `Delete` / `Panic` | 구조체 내 raw `entity_t` 멤버엔 미적용. 삭제 순서 엄격 보장 안 됨 |
| `Traversable` | Core | `up`/`cascade` 순회 & 이벤트 전파 허용 | 자동 `Acyclic`. 없으면 `up` 쿼리 생성 실패 |
| `Acyclic` | Constraint | 사이클 금지 (`ChildOf`, `IsA` 기본) | 비용 문제로 모든 사이클을 100% 에러로 막아주진 않음 |
| `Transitive` | Core | `R(A,B) && R(B,C) => R(A,C)` | 특정 term에서 끄려면 `Target|self` 사용 |
| `Reflexive` | Core | `R(X, X)` 자동 참 | 분류/동치 관계용 |
| `Symmetric` | Constraint | `(R, Y)` 추가/제거 시 `Y`에 `(R, X)` 반영 | 양방향 관계 (`TradesWith`) |
| `OneOf` | Constraint | 타겟이 특정 부모의 자식이도록 강제 | `OneOf(R)` 또는 `OneOf(R, Parent)` |
| `Relationship` | Constraint | 페어 1st 위치만 허용 | 단독/타겟 오용 시 **Panic** (`Trait` 관계 타겟만 예외) |
| `Target` | Constraint | 페어 2nd 위치만 허용 | 단독/관계 오용 시 **Panic** |
| `Trait` | Constraint | Trait 엔티티 표시 | `(With, Likes)`처럼 `Relationship`을 타겟에 둘 때 Panic 회피 |
| `PairIsTag` | Core | 페어를 무조건 Tag(데이터 0)로 취급 | 관계(1st)에 부착 시만 해석 (`ChildOf` 내장) |
| `With` | Core | `A` 추가 시 `B` 동반 추가 | `(A, T)` 추가 시 `(B, T)` 동반 추가 가능 |
| `Inheritable` | Core | `IsA` 상속 가능 사전 선언 | 쿼리 생성 후 나중에 상속 시작 시 디버그 순회 실패 방지 |
| `Final` | Constraint | `IsA` 상속 금지 + 쿼리 최적화 | |

## 2. Type Hooks vs Component Hooks
- **Type Hooks (`ctor`, `dtor`, `copy`, `move`, `cmp`, `equals`)**: 메모리/리소스 수명 전용. C `ECS_MOVE` 후에도 `src`에 `dtor`가 호출되므로 `src` 핸들을 반드시 `NULL`/invalid로 초기화한다.
- **Component Hooks (`on_add`, `on_replace`, `on_validate`, `on_set`, `on_remove`)**: 앱/엔진 백엔드 동기화 전용. 타입당 1개만 등록 가능, zero-size Tag 불가, Pair에도 적용됨.
- **`on_validate`**: `bool(flecs::entity, T&)`. `false` 반환 시 `on_set` 훅과 `OnSet` 옵저버 발화를 차단한다.

## 3. World Teardown 5단계 안전성
`ecs_fini()`는 ① 빈 엔티티 제외 루트 → ② 모듈/컴포넌트/옵저버/시스템 제외 → ③ 자식 없는 엔티티 → ④ 남은 루트 → ⑤ 나머지 일괄 삭제(이 단계에선 Cleanup Traits 미적용, 순서 미정의)로 동작한다. 따라서 **컴포넌트/시스템/옵저버는 반드시 `Module` 스코프에 넣어야** 리소스 정리 순서가 안전하다.
