# Cooking Workbench Source Index (`CookingWorkbench20261207`)

- **UE Asset Package (F Drive via `Content/` junction)**:
  - `/Game/Building/CookingWorkbench20261207/{Textures,Materials,Meshes,Props}`
  - Primary Meshes:
    - Player craftable workbench: `/Game/Building/CookingWorkbench20261207/Meshes/SM_CookingWorkbench_V2.SM_CookingWorkbench_V2`
    - Tavern clean tabletop stage: `/Game/Building/CookingWorkbench20261207/Meshes/SM_CookingWorkbench_V2_CleanStage.SM_CookingWorkbench_V2_CleanStage`
  - Footprint: `220 × 100 × 176 cm` -> Voxel grid `FIntVector(11, 5, 9)` (`PivotOffsetCm = (0, 0, -2)`)
- **Heavy Authoring Sources (F Drive)**:
  - `F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/`
    - `Blends/CookingWorkbench_V2.blend`
    - `ExportV2/SM_CookingWorkbench_V2[_CleanStage]_LOD{0,1,2}.fbx`
    - `SeasoningsAndDish/{Export,Textures,HeightmapDishes,ClayPotAndSoup,Hourglass,EatingSpoon,Icons}/`
    - `Icons/cooking_workbench.png`
  - `F:/FPSGAMEData/ArtProduction/SourceAssets/CookingWorkbench/{FlourSack20261209,CrystalDumplings20261209}/`
- **Receipts & Cleanup Manifest (F Drive)**:
  - `F:/FPSGAMEData/ArtProduction/CookingWorkbench20261207/ue_import_*_receipt.json`
  - `F:/FPSGAMEData/ArtProduction/StorageLayout/CookingFlourCloseout20261209/cleanup-manifest.json`（superseded V1 workbench `.blend`/`.fbx`/scripts & QA screenshots archived with SHA-256 verification）
- **Authoring & Import Scripts (D Drive)**:
  - `Tools/CookingWorkbench/{author_cooking_workbench_v2.py,import_cooking_workbench_v2_ue.py,author_cooking_props_and_stage.py,import_cooking_props_ue.py,author_aaa_seasonings_and_dish.py,author_egg_and_tomato_eggs.py,import_egg_and_dish_ue.py,author_heightmap_dishes.py,import_heightmap_dishes_ue.py,author_claypot_and_soup.py,import_claypot_and_soup_ue.py,author_cooking_hourglass.py,import_cooking_hourglass_ue.py,author_eating_spoon.py,import_eating_spoon_ue.py,author_flour_sack.py,import_flour_sack_ue.py,author_crystal_dumplings.py,import_crystal_dumplings_ue.py,render_dish_icons_2x1_topdown.py,fit_bowl_spoon_hands.py,author_bowl_spoon_eat_3p.py,save_bowl_spoon_eat_ue.py}`
