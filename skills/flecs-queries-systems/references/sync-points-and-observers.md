# Sync Points, Staging, Timers & Observers 레퍼런스

## 1. Staging, Sync Points & Multi-threading
- `world.progress()` 중 월드는 **Readonly**. `it.entity(i)`는 stage가 묶여 있지만, **컴포넌트에 저장된 핸들(`flecs::entity_view` 권장)** 은 반드시 `target.stage(it).destruct()` / `.add(...)`로 stage를 지정해야 한다.
- **Sync Point 어노테이션**:
  ```cpp
  world.system<const Position>("CullAndTag")
      .multi_threaded()
      .write<RenderVisible>()       // or .write(flecs::Wildcard) for destruct()
      .each([](flecs::entity e, const Position& p) {
          if (visible(p)) e.add<RenderVisible>();
          else e.remove<RenderVisible>();
      });
  ```
- **Immediate System (`.immediate()`)**: 단일 스레드 실행. `it.entity(i)` 변이는 여전히 `it.stage()`로 defer하고, 타 엔티티 즉시 변이만 `it.world()`를 사용한다.
- **디버깅**: `flecs::log::set_level(1)`을 켜면 스케줄러가 삽입하는 `merge` (sync point) 위치를 로그로 바로 확인할 수 있다.

## 2. Change Tracking (`detect_changes`) 표준 패턴
```cpp
// Reader (반드시 const / In으로 선언)
auto q_watch = world.query_builder<const Position>().detect_changes().build();

// Writer (수정 안 한 테이블은 반드시 skip())
world.system<Position, const Velocity>("Move")
    .each([](flecs::iter& it, size_t, Position& p, const Velocity& v) {
        // ...
    });

// Sync loop
if (q_watch.changed()) {
    q_watch.run([](flecs::iter& it) {
        while (it.next()) {
            if (!it.changed()) { it.skip(); continue; }
            // 변경된 테이블만 처리
        }
    });
}
```

## 3. Observers & Custom/Entity Events
- **Hooks vs Observers**: Hook은 1개/타입/단일컴포넌트/고속/값수정 가능; Observer는 다수/멀티텀·태그·커스텀이벤트/직접변이 금지.
- **Monitor (Enter/Leave)**:
  ```cpp
  world.observer<const VrHovered>()
      .event(flecs::Monitor) // 단독 지정만 허용, DontFragment 불가!
      .each([](flecs::iter& it, size_t i, const VrHovered&) {
          if (it.event() == flecs::OnAdd)      on_enter(it.entity(i));
          else if (it.event() == flecs::OnRemove) on_leave(it.entity(i));
      });
  ```
- **Filter term**: 고정 소스 `.src(Game)` 결합 시 `.filter()`를 붙이지 않으면 고정 소스 이벤트마다 `$this` 전체를 순회하므로 주의.
- **Propagate (`Self|Up`)**: `.term_at(1).parent()`로 부모 `OnSet` 이벤트를 `Traversable` 간선을 따라 자식으로 전파.
- **Custom & Entity Events**:
  - `widget.observe<Click>([](flecs::entity src){...})` / `widget.observe([](Resize& r){...})`
  - 즉시: `widget.emit<Resize>({100, 200});` / 스테이지 지연: `widget.stage(stage).enqueue<Resize>({100, 200});`
