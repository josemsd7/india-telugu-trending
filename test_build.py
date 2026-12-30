import datetime as dt
import json
import pathlib
import tempfile
import unittest
import io
from PIL import Image
from hero_badge import decorate_pilot, PILOT_ID
from build import chart, evidence, select, render, NAMES, activity_date, recent_selection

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
    def test_recency_windows_and_order(self):
        items = {str(i): {'evidence': {'id':'tt1234567','type':'movie','ottReleaseDate':date}, 'ranks':{}}
                 for i,date in enumerate(['2026-12-16','2026-12-17','2026-12-30','2026-12-31'])}
        recent = recent_selection(items, 'movie', TODAY)
        self.assertEqual(list(recent), ['1','2'])
        self.assertEqual(recent['1']['activityDate'], '2026-12-17')
        for v in items.values(): v['evidence']['type']='series'
        self.assertEqual(list(recent_selection(items,'series',TODAY)),['0','1','2'])

    def test_episode_recency_is_season_specific_and_not_future(self):
        source='https://v3-cinemeta.strem.io/meta/series/tt31862809.json'
        row={'id':'tt31862809','type':'series','ottReleaseDate':'2026-07-30','latestAiredDate':'2026-12-30','reportedSeasons':[3], 'releaseListings':[
           {'season':3,'audioEvidence':'Telugu audio confirmed','airDateSource':source,'lastAiredDate':'2026-12-24'},
           {'season':4,'audioEvidence':'Unknown season','airDateSource':source,'lastAiredDate':'2026-12-30'},
           {'season':3,'audioEvidence':'Telugu audio confirmed','airDateSource':source,'lastAiredDate':'2027-01-14'},
           {'season':3,'audioEvidence':'Telugu audio confirmed','airDateSource':'https://example.com/other-series','lastAiredDate':'2026-12-29'},
           {'season':3,'airDateSource':source,'lastAiredDate':'2026-12-28'}]}
        self.assertEqual(activity_date(row,TODAY),'2026-12-24')
        result=recent_selection({'tt31862809':{'evidence':row,'ranks':{}}},'series',TODAY)
        self.assertEqual(result['tt31862809']['activityDate'],'2026-12-24')
        row['releaseListings']=[]
        self.assertEqual(activity_date(row,TODAY),'2026-07-30')
        self.assertFalse(recent_selection({'tt31862809':{'evidence':row}},'series',TODAY))

    def test_badge_pilot_only_and_preserves_metadata(self):
        original = {'id':PILOT_ID,'type':'movie','name':'Hail Mary','description':'Plot','poster':'https://example.com/poster.jpg','background':f'https://images.metahub.space/background/medium/{PILOT_ID}/img'}
        buf=io.BytesIO();Image.new('RGB',(1280,720),(60,90,120)).save(buf,format='JPEG')
        with tempfile.TemporaryDirectory() as d:
            decorated,report=decorate_pilot(original,{'source':'dub'},d,lambda _:buf.getvalue())
            self.assertEqual(report['status'],'rendered')
            self.assertEqual({k:v for k,v in decorated.items() if k!='background'},{k:v for k,v in original.items() if k!='background'})
            paths=list((pathlib.Path(d)/'hero-badges').glob('*.jpg'))
            self.assertEqual(len(paths),1)
            with Image.open(paths[0]) as image:self.assertEqual(image.size,(1280,720))
            for c,e in [(original,{'source':'original'}),(dict(original,id='tt1234567'),{'source':'dub'}),(dict(original,type='series'),{'source':'dub'})]:
                self.assertEqual(decorate_pilot(c,e,d,lambda _:self.fail('should not fetch')),(c,None))
            self.assertEqual(decorate_pilot(original,{'source':'dub'},d,lambda _:b'bad image')[0],original)

    def test_empty_recent_row_has_valid_pagination(self):
        with tempfile.TemporaryDirectory() as d:
            render(d,{'movie':[],'series':[]},{})
            for kind in ('movie','series'):
                route=pathlib.Path(d)/f'catalog/{kind}/{NAMES[kind][0]}.json'
                self.assertEqual(json.loads(route.read_text()),{'metas':[]})
                self.assertEqual(json.loads((route.with_suffix('')/'skip=0.json').read_text()),{'metas':[]})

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
