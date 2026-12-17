from pathlib import Path
import unreal as u
ed=u.get_editor_subsystem(u.UnrealEditorSubsystem)
print("PIE",bool(ed.get_game_world()),"map",ed.get_editor_world())
print("Maze in memory",u.find_object(None,"/Game/GameMaps/Design/L_HedgeMaze_Subject.L_HedgeMaze_Subject"))
print("Dirty maze packages",[p.get_name() for p in list(u.EditorLoadingAndSavingUtils.get_dirty_content_packages())+list(u.EditorLoadingAndSavingUtils.get_dirty_map_packages()) if "HedgeMaze" in p.get_name()])
for path in ["/Game/Dungeons/HedgeMaze/PlanA28/Materials/M_HM_A28_DryLeaf","/Game/Dungeons/HedgeMaze/PlanA24/Materials/M_HM_A24_Nursery","/Game/Dungeons/HedgeMaze/PlanA29/Materials/M_HM_A29_Undergrowth"]:
    print("HM30 editor-resident",path,bool(u.find_object(None,path+"."+path.rsplit('/',1)[-1])))
