# Flecs v4.2 Query & FQL 치트시트

## 1. 캐싱, 콜백 & Field 규칙 (0-based)
- `EcsQueryCacheDefault` (엔티티/이름 연결 시 `Auto`, 아니면 `None`), `Auto`, `All`, `None`.
- C++ `each`: `[](Position& p, const Velocity& v)`, `[](flecs::entity e, ...)`, `[](flecs::iter& it, size_t i, ...)`. Tag는 `.with<Tag>()`로 빼고, Optional은 `Velocity*` 포인터 사용.
- C++ `run`: `while (it.next()) { auto p = it.field<Position>(0); for (auto i : it) ... }` (`In` term에 non-const `field<T>()` 호출 시 assert).
- **`Or` 체인 병합**: `A || B`는 **단일 field**로 합쳐지므로 이후 term 인덱스가 1 감소한다. 실제 타입은 `it.id(idx)`로 판별 후 `it.range().get<T>()` (C: `ecs_table_get_id`)로 읽는다.
- **Singleton / Fixed Source**: C에서 `ecs_field(&it, Gravity, 1)`는 배열이 아니라 단일 포인터 `g->value`로 접근한다.

## 2. Operators & Access Modifiers
- Operators: `And`(`,`), `Or`(`||`), `Not`(`!`), `Optional`(`?`), `PredEq`(`==`, `!=`), `PredMatch`(`~=`, `"!sub"`), `AndFrom`(`and|`), `OrFrom`(`or|`), `NotFrom`(`not|`), Query Scope (`!{ a, b }`, `Not`만 지원, 첫 term 불가).
- Access: `[in]`(`const T`), `[out]`, `[inout]`(owned 기본), `[none]`(태그 기본, 매칭만), `[filter]`(Observer 전용, 트리거 제외).

## 3. Traversal, Wildcards, Variables, `group_by`, `order_by`
- Traversal (`Traversable` 관계 필수): `self`, `up` (기본 `ChildOf`), `cascade` (breadth-first, 캐시 필수), `desc` (`cascade|desc` 역순).
  - 상속/전이 끄기: `Unit|self`, `LocatedIn($this, SF|self)`.
- Wildcards: `*` (`Wildcard`: 매칭 쌍마다 반복) vs `_` (`Any`: 엔티티당 최대 1회, `it.targets(idx, ...)`로 모든 타겟 조회).
- Variables: `$var`, `$_anon`, lookup `$var.child_name`, Fact 판정 `q.iter().set_var(v, e).is_true()`.
- `group_by<Rel>()`: 캐시 쿼리 전용. `q.set_group(id)`, `on_group_create`/`on_group_delete` (`q.group_ctx(id)`). `q.groups()` 맵 순회 순서는 미보장.
- `order_by<T>(cmp)`: 2단계 Quicksort. 정렬 기준 컴포넌트는 `[in]` 권장.

## 4. FQL 문법 빠른 예
```text
Position, [in] Velocity, !Dead, ?Shield, Armor || Barrier
(Likes, $target), Healthy($target), $target != Bob, $target ~= "!Temp"
!{ Stunned, Frozen }, (Inventory, *), (Tags, _), Transform(up|cascade)
!Powered($this.cockpit), Movement.dir($this, Left), and|BasePrefab
```
*(주의: v4 FQL은 `$this` 소문자, `auto_override | Comp` 소문자, `Gravity(game|self|up ChildOf)` 공백 구분을 사용한다.)*
