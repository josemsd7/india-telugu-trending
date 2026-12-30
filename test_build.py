import datetime as dt
import json
import pathlib
import tempfile
import unittest
from build import chart, evidence, select, render, NAMES

NOW = dt.datetime(2026, 12, 30, tzinfo=dt.timezone.utc)
TODAY = NOW.date()

class Tests(unittest.TestCase):
    def test_verified_id_and_release_gate(self):
        rows = [{'id':'tt1234567','name':'A','ottReleaseDate':'2026-12-29','platforms':['Netflix']}, {'id':'tt7654321','name':'Future','ottReleaseDate':'2026-12-31','platforms':['Netflix']}, {'id':'tt1111111','name':'Unknown','platforms':['Prime Video']}, {'id':'tt2222222','name':'Series','type':'series','ottReleaseDate':'2026-12-29','platforms':['ZEE5']}]
        self.assertEqual(set(evidence({'checkedAt':NOW.isoformat(),'accepted':rows},'movie','original',TODAY,NOW)),{'tt1234567'})
    def test_stale_evidence_fails(self):
        with self.assertRaises(ValueError): evidence({'checkedAt':'2026-12-20T00:00:00Z','accepted':[{}]},'movie','dub',TODAY,NOW)
    def test_chart_order_and_id_prefix(self):
        self.assertEqual(chart({'metas':[{'id':'streamradar:series:1'},{'id':'tt1234567','type':'movie'},{'id':'tt7654321','type':'series'},{'id':'tt2345678','type':'series'}]},'series'), [('tt7654321',3),('tt2345678',4)])
    def test_union_rank_dedupe_and_no_guess(self):
        a={v:{'name':v} for v in ['tt1234567','tt7654321','tt2345678']}
        matches=select(a,[('tt9999999',1),('tt7654321',2)],{'netflix':[('tt1234567',1),('tt7654321',2)],'prime':[('tt2345678',1),('tt1234567',2)]})
        self.assertEqual(list(matches),['tt7654321','tt1234567','tt2345678'])
        self.assertEqual(matches['tt7654321']['ranks'],{'IndiaStreams':2,'netflix':2})
        self.assertNotIn('tt9999999',matches)
    def test_empty_chart_fails(self):
        with self.assertRaises(ValueError): chart({'metas':[]},'movie')
    def test_stremio_protocol_exact_end(self):
        data={'movie':[{'id':'tt1234567'}],'series':[{'id':'tt7654321'}]}
        with tempfile.TemporaryDirectory() as d:
            render(d,data,{})
            root=pathlib.Path(d)
            man=json.loads((root/'manifest.json').read_text())
            self.assertEqual(man['resources'],['catalog'])
            self.assertEqual(len(man['catalogs']),2)
            for k in data:
                self.assertEqual(json.loads((root/f'catalog/{k}/{NAMES[k][0]}/skip=1.json').read_text()),{'metas':[]})
                self.assertEqual(json.loads((root/f'catalog/{k}/{NAMES[k][0]}.json').read_text())['metas'],data[k])
if __name__=='__main__': unittest.main()
