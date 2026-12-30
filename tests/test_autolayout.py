import os,sys,unittest
sys.path.insert(0,os.path.join(os.path.dirname(__file__),".."))
from designcore import autolayout as A
def el(w,h,**k): return {"kind":"rect","x":0,"y":0,"w":w,"h":h,**k}
class T(unittest.TestCase):
 def test_row_gap_padding_hug(self):
  r=A.layout([el(100,40),el(80,40)],x=10,y=20,gap=16,padding=24)
  self.assertEqual((r["elements"][0]["x"],r["elements"][1]["x"]),(34,150)); self.assertEqual(r["width"],244)
 def test_space_between_center_align(self):
  r=A.layout([el(50,20),el(50,60)],width=300,height=100,justify="space-between",align="center",padding=0)
  self.assertEqual(r["elements"][1]["x"],250); self.assertEqual(r["elements"][0]["y"],20)
 def test_col_wrap_fill_stretch(self):
  r=A.layout([el(90,30),el(90,30),el(90,30)],width=200,gap=10,wrap=True)
  self.assertEqual(r["lines"],2)
  r=A.layout([el(50,20),el(50,20,layout_sizing="fill")],width=300,gap=0)
  self.assertEqual(r["elements"][1]["w"],250)
  r=A.layout([el(50,20),el(50,60)],align="stretch"); self.assertEqual(r["elements"][0]["h"],60)
 def test_constraints(self):
  els=[el(100,40,constraint_x="right"),el(100,40,constraint_x="stretch"),el(100,40,constraint_x="center")]
  for e in els: e["x"]=100
  o=A.apply_constraints(els,400,300,600,300)
  self.assertEqual((o[0]["x"],o[1]["w"],o[2]["x"]),(300,300,200))
 def test_css_and_errors(self):
  self.assertIn("justify-content:space-between",A.to_css(justify="space-between"))
  with self.assertRaises(ValueError): A.layout([],direction="diag")
if __name__=="__main__": unittest.main()
