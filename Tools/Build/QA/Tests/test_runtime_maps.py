"""Offline map coverage checks using isolated source trees and synthetic receipts."""
import json
from pathlib import Path
import sys
import unittest
import uuid

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Audit'))
import runtime_maps as audit


class MapCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract=audit.catalog(audit.ROOT)
        cls.worlds=cls.contract['worlds']
        cls.maps=set(cls.worlds.values())
        cls.work=audit.ROOT/'Work/QACookScope'/('map-tests-'+uuid.uuid4().hex[:12])
        cls.work.mkdir(parents=True)

    def receipts(self, drop_cook=(), drop_stage=(), native_ticket='abc', extra=()):
        directory=self.work/self._testMethodName
        directory.mkdir()
        native=directory/'map-inputs.txt'
        cook=directory/'ReferencedSet.txt'
        stage=directory/'Manifest_UFSFiles_Win64.txt'
        asset='/Game/Building/SM_House'
        expected=self.maps|{asset}
        native.write_text('# '+native_ticket+'\n'+'\n'.join('@'+n for n in self.maps)+'\n+'+asset+'\n',encoding='utf8')
        cook.write_text('\n'.join(n.lower() for n in expected if n not in drop_cook),encoding='utf-8-sig')
        rows=['FPSGAME/Content/'+n[6:]+('.umap' if n in self.maps else '.uasset')+'\tSTAMP' for n in expected if n not in drop_stage]
        stage.write_text('\n'.join(rows+list(extra)),encoding='utf-8')
        return audit.receipt(self.contract,cook,stage,native,'abc')

    def test_full(self):
        audit.require_success(self.receipts())

    def test_missing_buildings(self):
        name=self.worlds['buildings']
        report=self.receipts([name],[name],extra=['FPSGAME/Content/'+name[6:]+'.uasset\tSTAMP'])
        self.assertEqual([name],report['missingCook'])
        self.assertEqual([name],report['missingStage'])
        with self.assertRaises(ValueError): audit.require_success(report)

    def test_same_leaf_different_owners(self):
        self.assertEqual(self.worlds['terrain'].split('/')[-1],self.worlds['forest'].split('/')[-1])
        self.assertEqual(self.receipts(drop_stage=[self.worlds['terrain']])['missingStage'],[self.worlds['terrain']])

    def test_hosted_dungeon_missing_on_disk(self):
        self.assertEqual(self.receipts(drop_stage=[self.worlds['cavern']])['missingStage'],[self.worlds['cavern']])

    def test_omitted_house(self):
        self.assertEqual(self.receipts(drop_cook=['/Game/Building/SM_House'])['missingCook'],['/Game/Building/SM_House'])

    def test_stale_native_receipt(self):
        with self.assertRaises(ValueError):audit.require_success(self.receipts(native_ticket='another'))

    def test_unknown_loader(self):
        src=self.work/'Source/FPSGAME'
        src.mkdir(parents=True)
        (src/'Future.cpp').write_text('// UGameplayStatics::OpenLevel(W,Other);\n'
            'ULevelStreamingDynamic::LoadLevelInstance(\nthis, Resolve(Slot), Pos, Rot, Ok);',encoding='utf-8')
        _,sites,problems=audit.discover(self.work,self.contract,self.maps)
        self.assertEqual(1,len(sites))
        self.assertIn('Unreviewed map loader',problems[0])

    def test_unregistered_blueprint_target(self):
        stray='/Game/Examples/L_DoNotShip'
        with self.assertRaises(ValueError):
            audit.check_embedded(self.contract,{stray:{self.worlds['village']+'.umap'}},set(),{stray})

    def test_declared_omitted_map(self):
        root=self.work/self._testMethodName
        (root/'Config/Packaging').mkdir(parents=True)
        (root/'Source/FPSGAME').mkdir(parents=True)
        (root/'Config/DefaultGame.ini').write_text('+DirectoriesToAlwaysCook=(Path="/Game/WorldGeneration")\n'
            '+DirectoriesToNeverCook=(Path="/Game/GameMaps/Design")\n',encoding='utf-8')
        (root/'Config/DefaultEngine.ini').write_text('GameDefaultMap='+self.worlds['hub'],encoding='utf-8')
        (root/'Config/Packaging/MapLoaders.tsv').write_text('',encoding='utf-8')
        (root/'Source/FPSGAME/FPSGAME.Build.cs').write_text('',encoding='utf-8')
        issues=audit.validate(root,self.contract,{},[self.worlds['village']])['issues']
        for marker in ('NeverCook','MapsToCook differs','Missing, empty','UAT -map','Missing serialized binding'):
            self.assertTrue(any(marker in s for s in issues),marker)


if __name__=='__main__':
    unittest.main(verbosity=2)
