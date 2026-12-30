-- Compare both actual green arrow vertex streams in the packed scene.
assert(getNumSelected()==2)
for i=0,1 do
    local id=getSelection(i)
    local n,colors=getShapeVertexColors(id)
    assert(n==getShapeVertexPositions(id) and n>=7)
    for j=1,#colors,4 do
        assert(math.abs(colors[j]-.038)<.001 and math.abs(colors[j+1]-1)<.001 and
               math.abs(colors[j+2]-.104)<.001 and math.abs(colors[j+3]-1)<.001)
    end
end
