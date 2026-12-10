// 导出 Gerber zip 并以 base64 返回，配合 README 里的 python 片段落盘。
// lceda-pro invoke --session <id> --code-file dump_gerber.js --timeout 300000
const NAME = 'art-board_gerber';

const boards = await eda.dmt_Board.getAllBoardsInfo();
if (!boards || !boards.length) throw new Error('没有板子');
const board = await eda.dmt_Board.getBoardInfo(boards[0].name);
const pcbUuid = board.pcb.uuid;
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000);
await eda.dmt_EditorControl.activateDocument(tabId);

const file = await eda.pcb_ManufactureData.getGerberFile(
  NAME,
  false,
  'mm',
  { integerNumber: 4, decimalNumber: 6 }
);
if (!file) throw new Error('getGerberFile 返回 undefined');

const buf = new Uint8Array(await file.arrayBuffer());
let s = '';
const CH = 0x8000;
for (let i = 0; i < buf.length; i += CH) {
  s += String.fromCharCode.apply(null, buf.subarray(i, i + CH));
}
return { name: file.name || NAME + '.zip', size: buf.length, b64: btoa(s) };
