assert(getNumSelected()==2)
for i=0,1 do
    local id=getSelection(i)
    local n,colors=getShapeVertexColors(id)
    local points=getShapeVertexPositions(id)
    assert(n==points and n>100)
    for j=1,#colors,4 do
        assert(math.abs(colors[j]-1)<0.001 and math.abs(colors[j+1]-.30)<.001 and
               math.abs(colors[j+2]-.008)<.001 and math.abs(colors[j+3]-1)<.001)
    end
    print(getName(id),n)
end
