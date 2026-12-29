"""Inject synthetic controls in a scratch copy only. Use a disposable browser profile."""

from recept.review import ROOT, D

page = (D / "calibration.html").read_text()
probe = """
<script>
localStorage.clear()
let blocked=false
window.alert=()=>{blocked=true}
if(completed().length)throw Error('nonempty profile')
$('who').value='synthetic-test'
for(const k of rubric.dimensions)$(k).value='4'
for(const k of rubric.flags)$(k).value='no'
$('critical_semantic').value='yes'
$('decision').value='accept'
save(true)
if(!blocked||completed().length)throw Error('unsafe acceptance')
$('decision').value='reject'
document.querySelector('article input').checked=true
save(false)
$('next').click()
$('back').click()
if($('grammar').value!=='4'||!document.querySelector('article input').checked)throw Error('draft')
save(true)
if(completed().length!==1)throw Error('save')
let blob
URL.createObjectURL=b=>{blob=b;return 'about:blank'}
HTMLAnchorElement.prototype.click=()=>{}
$('download').click()
blob.text().then(text=>{
 const o=document.createElement('output')
 o.textContent=text
 document.body.replaceChildren(o)
 localStorage.clear()
})
</script>
"""
(ROOT / ".cache/review-test.html").write_text(page + probe)
