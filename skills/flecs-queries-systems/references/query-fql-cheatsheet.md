# Flecs v4.2.0 Query & FQL 치트시트

## 1. 캐싱, `query_flags`, 콜백 & Field 규칙 (0-based)
- **Cache kinds**: `EcsQueryCacheDefault` (엔티티/이름 연결 시 `Auto`, 아니면 `None`), `Auto`, `All`, `None`.
- **`query_flags`**:
  - `EcsQueryMatchPrefab`: 기본 제외되는 `Prefab` 엔티티를 필드를 채우지 않고 빠르게 매칭(`Optional`보다 고속).
  - `EcsQueryMatchDisabled`: 비활성화된(`Disabled`) 엔티티도 함께 매칭.
  - `EcsQueryMatchEmptyTables`: 빈 테이블 관리 비용을 끄는 대신 **`run` 콜백에서 `it.count() == 0`을 직접 가드**해야 함(주기적 `ecs_delete_empty_tables`와 병행).
- **단발/탐색 패턴**:
  - `world.each([](flecs::entity e, Position& p) { ... });` (임시 ad-hoc 조회).
  - `flecs::entity hit = q.find([](Position& p) { return p.x > 10; });` (미발견 시 falsy).
  - **`LOCKED_STORAGE` 회피 (순회 중 구조 변경)**:
    ```cpp
    auto stage = world.get_stage(0);
    q.iter(stage).each([](flecs::entity e) { e.destruct(); });
    stage.merge();
    ```
- **C++ `each` / `run`**:
  - `each`: `[](Position& p, const Velocity& v)`, `[](flecs::entity e, ...)`, `[](flecs::iter& it, size_t i, ...)`. Tag는 `.with<Tag>()`로 빼고, Optional은 `Velocity*` 포인터 사용.
  - `run`: `while (it.next()) { auto p = it.field<Position>(0); for (auto i : it) ... }` (`In` term에 non-const `field<T>()` 호출 시 assert; 루프 중간 `break` 시 **`it.fini()`** 필수!).
- **`Or` 체인 병합**: `A || B`는 **단일 field**로 합쳐지므로 이후 term 인덱스가 1 감소한다. 실제 타입은 `it.id(idx)`로 판별 후 `it.range().get<T>()` (C: `ecs_table_get_id`)로 읽는다.
- **Singleton / Fixed Source**: C에서 `ecs_field(&it, Gravity, 1)`는 배열이 아니라 단일 포인터 `g->value`로 접근한다.

## 2. Operators & Access Modifiers
- Operators: `And`(`,`), `Or`(`||`), `Not`(`!`), `Optional`(`?`), `PredEq`(`==`, `!=`), `PredMatch`(`~=`, `"!sub"`), `AndFrom`(`and|`), `OrFrom`(`or|`), `NotFrom`(`not|`), Query Scope (`!{ a, b }`, `Not`만 지원, 첫 term 불가).
- Access: `[in]`(`const T`), `[out]`, `[inout]`(owned 기본), `[none]`(태그 기본, 매칭만), `[filter]`(Observer 전용, 트리거 제외).

## 3. Traversal, Wildcards, Variables, `group_by` vs `order_by`
- Traversal (`Traversable` 관계 필수): `self`, `up` (기본 `ChildOf`), `cascade` (breadth-first, 캐시 필수), `desc` (`cascade|desc` 역순).
  - 상속/전이 끄기: `Unit|self`, `LocatedIn($this, SF|self)`.
- Wildcards: `*` (`Wildcard`: 매칭 쌍마다 반복) vs `_` (`Any`: 엔티티당 최대 1회, `it.targets(idx, ...)`로 모든 타겟 조회).
- Variables: `$var`, `$_anon`, lookup `$var.child_name`, Fact 판정 `q.iter().set_var(v, e).is_true()`.
- **Dependent Variables**: `(Likes, $a) || (Eats, $f), Friendly($a), Healthy($f)`처럼 조건부/`Optional` (`?(DockedTo, $o), Planet($o)`) term에서 바인딩된 변수는 해당 분기가 매칭될 때만 후속 term 평가.
- **Member Value Queries (`Queries.md`)**: `ecs_entity_t` 멤버를 리플렉션 등록하면 구조 변경 없이 멤버 값으로 필터링 가능(`Movement.value($this, Left)` / C `first.name = "Movement.value"`). 단 인덱스 가속 없이 인스턴스마다 평가하므로 고빈도 변경용으로만 사용.
- **`group_by<Rel>()` vs `order_by<T>(cmp)` 트레이드오프**:
  - `group_by`: 캐시 쿼리 전용. 그룹 ID 오름차순으로 테이블을 묶어 **$O(1)$ 테이블 삽입**으로 매우 빠름. `.set_group(id)`로 특정 그룹만 순회; `q.groups()` 순회 순서는 미보장.
  - `order_by`: 2단계 Quicksort (테이블 내부 + 슬라이스 목록). **정렬 기준 컴포넌트는 `[in]`(`const`)** 으로 지정해야 매 프레임 불필요한 재정렬을 피함. 테이블이 많고 슬라이스가 잘게 쪼개지면 비용이 크므로 변경이 드문 데이터에 사용.

## 4. FQL 문법 빠른 예
```text
Position, [in] Velocity, !Dead, ?Shield, Armor || Barrier
(Likes, $target), Healthy($target), $target != Bob, $target ~= "!Temp"
!{ Stunned, Frozen }, (Inventory, *), (Tags, _), Transform(up|cascade)
!Powered($this.cockpit), Movement.dir($this, Left), and|BasePrefab
```
*(주의: v4 FQL은 `$this` 소문자, `auto_override | Comp` 소문자, `Gravity(game|self|up ChildOf)` 공백 구분을 사용한다.)*
