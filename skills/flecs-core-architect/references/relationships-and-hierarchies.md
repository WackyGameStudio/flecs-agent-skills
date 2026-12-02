# Relationships & Hierarchies 레퍼런스 (`Flecs v4.2.0`)

## 1. 관계(Relationship) 도입 6가지 설계 신호 (`DesignWithFlecs.md`)
다음 중 하나에 해당하면 단일 컴포넌트 대신 **Pair `(Relationship, Target)`** 설계를 선택한다:
1. 컴포넌트 안에 다른 `entity` 핸들을 저장하고, 특정 대상을 가리키는 모든 엔티티를 역조회해야 할 때.
2. 멤버 구성이 같은 여러 컴포넌트를 만들고 각 타입별 중복 시스템을 작성하고 있을 때.
3. 한 엔티티에 **같은 타입의 컴포넌트를 여러 개**(예: 시작/끝 위치, 슬롯별 스탯) 부착해야 할 때.
4. 인벤토리·장비 슬롯 같은 컨테이너 구조를 설계할 때.
5. 월드 셀·레이어 등으로 엔티티를 그룹핑하고 특정 셀 소속 엔티티를 빠르게 찾을 때.
6. `enum` 컴포넌트를 붙이면서 개별 열거 상수 단위로 쿼리 필터링하고 싶을 때.

## 2. Relationship Components — Pair 데이터 타입 결정 4단계 규칙
Pair `(First, Second)`의 실제 저장 데이터 타입은 아래 순서대로 결정된다(최대 1개 타입):
1. `First`, `Second` 모두 태그이면 → Pair는 **태그** (데이터 없음).
2. `First`에 **`flecs::PairIsTag`** trait가 있으면 → `Second`가 데이터 컴포넌트여도 Pair는 **태그** (`ChildOf` 등).
3. `First`가 데이터 컴포넌트이면 → Pair 데이터 타입은 **`First`** (`e.set<Eats>(Apples, {3.0f})`).
4. `Second`가 데이터 컴포넌트이면 → Pair 데이터 타입은 **`Second`** (`e.set<Begin, Position>({1, 2})` / `e.set<End, Position>({5, 6})` — **동일 컴포넌트 다중 부착 패턴**!).

## 3. Relationship 조회 · 검사 API (C++20 / C11)
```cpp
// 존재 / 타겟 조회
bool likes_bob = e.has<Likes>(bob);
bool likes_any = e.has<Likes>(flecs::Wildcard);
flecs::entity first_target = e.target<Likes>();        // n번째 타겟: e.target<Likes>(idx)
e.each<Likes>([](flecs::entity tgt) { /* 모든 타겟 */ });

// 엔티티가 가진 모든 ID / Pair 검사
e.each([](flecs::id id) {
    if (id.is_pair()) {
        flecs::entity rel = id.first();
        flecs::entity tgt = id.second();
    }
});
```
- **C API 루프 검사 (`Relationships.md`)**: `ecs_search_offset(world, table, cur + 1, ecs_pair(Eats, EcsWildcard), 0)` + `ecs_pair_second(world, ids[cur])`.

## 4. 계층 순회(DFS / BFS) · Namespacing · `doc` 표시명
- **DFS (깊이 우선 재귀)**: `ChildOf` 트리를 코드에서 재귀 순회할 때는 `parent.children([](flecs::entity ch) { ... })` (`it.table == NULL` 경로이므로 구조 변경 시 `defer`/stage 유의).
- **BFS (너비 우선 / 부모→자식 순서)**: 쿼리에 `.term_at(1).cascade()` (`ChildOf`) 또는 `.group_by(flecs::ParentDepth)` (`Parent`) 사용.
- **Namespacing & Lookup**: `ChildOf` 스코프 안에서는 이름이 고유해야 하며, C는 `.` / C++는 `::` 구분자를 사용한다(`world.lookup("app::Ui::Panel")`, `e.path()` — 내부 해시맵 $O(1)$ 조회).
- **비고유 UI/에디터 표시명 (`FLECS_DOC`)**: `e.set_doc_name("Enemy Goblin")` (`e.doc_name()`)은 중복을 허용하며 경로 이름과 분리된다.

## 5. 관계 성능 & 파편화 규칙
- 새 `(Rel, Target)` 조합은 새 아키타입 **테이블**을 생성한다(Pair 인덱싱 자체는 테이블 캐시 덕분에 조회 $O(1)$).
- 타겟 개수가 수백~수만 개 이상(고유 ID/인벤토리/셀 등)으로 늘어나는 관계에는 반드시 **`flecs::DontFragment`**를 부착해 테이블 폭증을 차단한다.
- 와일드카드 쿼리 `(Rel, *)` / `(*, Target)`는 캐시/인덱스 지원은 받으나 테이블 수가 과도하면 매칭 목록이 커지므로, 정적/고정 대상 쿼리와 분리 설계한다.
