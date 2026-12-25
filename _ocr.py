import traceback
try:
    import easyocr
    reader = easyocr.Reader(['ru','en'], gpu=False, verbose=False)
    res = reader.readtext(r"C:\Users\expre\.openclaw\workspace\media\inbound\openclaw-staged-0ac48b6a-1534-48f1-8f74-1c3466ce3188\input-image---b3fe3679-c082-484d-8f2b-d2e43900ab25.png")
    lines = [f"{conf:.2f} | {text}" for bbox, text, conf in res]
    open('_ocr2.txt','w',encoding='utf-8').write("\n".join(lines) + f"\nDONE {len(res)}")
    print("written", len(res))
except Exception as e:
    open('_ocr2.txt','w',encoding='utf-8').write("ERROR: " + repr(e) + "\n" + traceback.format_exc())
    print("error")
