# Flecs Script v4 문법 및 런타임 바인딩 레퍼런스

## 1. 헤더 & 엔티티 · 컴포넌트 문법
```flecs
module app.scene
include shared/materials   // 상대경로만 허용 (.. / 절대경로 금지)
using flecs.script.*

struct Position(x: f32, y: f32, z: f32)
enum Kind(Crate, Tree, Creature)

// @tree Parent (prefab/template 기본), 일반 엔티티 기본 @tree ChildOf
prefab CratePrefab {
    @tree Parent
    Position: {0, 0, 0}    // 전체 대입 (미지정 필드 초기화)
    Kind: {Crate}
    lid { Position: {0, 1, 0} }
}

crate_01 : CratePrefab {
    Position = {x: 12}     // 부분 대입 (y, z 유지; 미보유 시 실패)
}

$ { TimeOfDay: { t: 0.5 } } // 싱글턴 설정
```

## 2. 변수, 표현식, 제어문 & Templates
- 변수: `const x = 10`, `export const`, `mut hover = false`, `export mut score = 0`.
- 표현식: `match x { 1, 2: 10; _: 100 }`, `Game[Level].width`, `Player?[OnFire]`, `new Foo { ... }`, 문자열 보간 `"lot_{row}_{col}"`, `"{val:.2}"`, 벡터 swizzle `p.zyx`.
- 제어문: `if ... else if ... else ...`, `for i in 0..10`, `for (k, idx, v) in map`.
- **Template + 인터페이스 다형성 + Async**:
```flecs
struct Facade(height: f32)
template BrickFacade : Facade { box { Height: {height} } }

template Building {
    prop facade: value(Facade) = BrickFacade
    prop floors = 2
    mut active = false
    for i in 0..floors {
        "floor_{i}" { facade: {height: 2.5} }
    }
    async {
        while true {
            await on.activate(this)
            active = !active
        }
    }
}
```
- **부모 템플릿 참조**: `template RadioButton : parent RadioGroup` (부모 `prop`/`mut` 읽기·수정 가능).

## 3. C/C++ 스크립트 런타임 & 함수/이벤트 바인딩
- 단발 실행: `world.script_run("name", code)` / `world.script_run_file("scene.flecs")`
- 파싱 분리: `auto s = world.script_parse(...)` (`ecs_script_eval`, `ecs_script_free`)
- Managed Script: `auto sc = world.script("Scene").filename("scene.flecs").run();` → `world.script_update(sc, new_code);` (실패 시 월드 무변경 + `sc.get<flecs::Script>().error` 확인)
- 함수/메서드/비동기: `world.function("sum")...` (`ecs_function`), `world.method<T>("add")...` (`ecs_method`), `ecs_async_function` + `ecs_script_future_resolve`/`reject_id`/`release`
- 스크립트 변수 C++ 접근: `world.const_var`, `world.get_const_var`, `world.mut_var`, `world.set_mut_var` (OnSet 재평가)
- 수학 애드온(`FLECS_SCRIPT_MATH`): `flecs.script.math` (`cos`, `sin`, `lerp`, `smoothstep`, `perlin2`, `Rng` 등)
