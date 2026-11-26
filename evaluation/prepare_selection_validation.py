"""Author-defined fresh validation fixture and original-PDF anchor cross-check."""
import hashlib
import json
from pathlib import Path
import re
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
O = 'Introduction to Operating Systems.pdf'
N = 'networking summary.pdf'
C = 'OS lecture 2 - System Services25-1.pdf'
D = 'OS lecture 7-Deadlocks_25-1.pdf'
M = 'Candelaria_ListeningtoMusic_9e_PPT_CH23.pdf'


def norm(text):
    return re.sub(r'[^\w]', '', text.casefold())


def main():
    from pypdf import PdfReader
    corpus = json.loads((ROOT / 'evaluation/private/selection-capture-2026-11-23.json').read_text(encoding='utf-8'))['corpus']
    cases = []
    def unit(file, page, fact, anchor):
        ids = [p['id'] for p in corpus if p['metadata'].get('file_name') == file
               and str(p['metadata'].get('page_label')) == str(page) and norm(anchor) in norm(p['text'])]
        if not ids:
            raise ValueError((file, page, anchor))
        return dict(fact=fact, passage_ids=ids, file=file, page=page, source_anchor=anchor)
    def add(i, q, course, kind, tags, units, expected, history=None):
        cases.append(dict(id=i, question=q, course=course, kind=kind, tags=tags.split(),
                          answerable=kind == 'supported', required_units=units,
                          expected_behavior=expected, history=history or []))
    add('v01_interrupt_resume', 'For an input device that signals at unpredictable times, why use interrupts rather than repeatedly polling it, and how does the CPU resume its previous work?', 'Operating Systems', 'supported', 'new_topic paraphrase multipart multiple_passages', [
        unit(O, 6, 'Interrupts suit unscheduled peripheral events; repeated polling otherwise wastes CPU time.', 'Most suitable when the CPU'),
        unit(O, 7, 'Save CPU state/program counter before service and restore it to continue afterward.', 'saves its state')], 'Cover event scheduling/CPU work and state save/restore; do not claim polling is always inappropriate.')
    add('v02_interrupt_priority', 'Which interrupt inputs can a critical program temporarily ignore, which are reserved for critical events, and where can interrupt priority be decided?', 'Operating Systems', 'supported', 'new_topic paraphrase multipart', [
        unit(O, 8, 'Maskable inputs may be masked by critical programs; unmaskable inputs detect critical events.', 'Some are maskable'),
        unit(O, 8, 'Priority may be implemented in hardware with an encoder or in software by polling in programmed order.', 'Prioritization can happen')], 'Distinguish maskability and both priority mechanisms.')
    add('v03_connections', 'According to the networking notes, how does a bridge differ from a router, and what address does a local switch use to forward packets?', 'Networking', 'supported', 'new_topic multipart misleading_heading', [
        unit(N, 8, 'Bridge connects LANs using the same protocol; router connects different networks/protocols in these notes.', 'Connects two LANs'),
        unit(N, 8, 'The local switch forwards using device MAC addresses.', 'based on their MAC addresses')], 'Use course definitions; distinguish MAC from IP. Requested information is below the Hybrid Topology heading.')
    add('v04_tcp_followup', 'How does it put arriving pieces back into the correct order?', 'Networking', 'supported', 'new_topic paraphrase followup', [
        unit(N, 12, 'TCP numbers packets and reassembles them using sequence and acknowledgement numbers.', 'Packets are numbered')], 'Resolve it as TCP and explain numbered-packet reassembly.', [dict(role='user', content='Explain how TCP sends a stream of bytes.'), dict(role='assistant', content='TCP breaks the stream into IP packets.')])
    add('v05_linker_loader', 'After compilation creates object files, what three jobs does the linker perform, and what does the loader do before the program runs?', 'Operating Systems', 'supported', 'new_topic multipart multiple_passages', [
        unit(C, 13, 'Combine object files into one executable.', 'combine'),
        unit(C, 14, 'Link reusable precompiled library files.', 'linking'),
        unit(C, 14, 'Resolve cross-file references; unresolved references cause a linker error.', 'cross-file dependencies'),
        unit(C, 14, 'Loader loads into memory, adjusts addresses and starts execution.', 'The loader then prepares')], 'Include all three linker jobs and distinguish loader responsibilities.')
    add('v06_boot_configuration', 'In the BIOS multistage boot process, where is the second loader found? Also, where does GRUB obtain startup parameters and what can a user change at boot time?', 'Operating Systems', 'supported', 'new_topic multipart multiple_passages', [
        unit(C, 17, 'The firmware loader loads a second loader at the disk boot block.', 'fixed disk location'),
        unit(C, 18, 'GRUB reads a configuration file at startup.', 'GRUB configuration file'),
        unit(C, 18, 'GRUB permits kernel-parameter changes and choosing kernels at boot time.', 'selecting among different kernels')], 'Cover boot block, configuration and both changes; do not invent a platform-specific path.')
    add('v07_graph_cycle', 'Does a cycle in a resource-allocation graph always prove deadlock? Contrast one instance of each resource type with several instances, and say what no cycle tells us.', 'Operating Systems', 'supported', 'new_subtopic multipart paraphrase', [
        unit(D, 13, 'With one instance of each type, a cycle implies deadlock.', 'exactly one instance'),
        unit(D, 13, 'With several instances a cycle is necessary but not sufficient; no cycle means no deadlock.', 'no cycles')], 'Do not claim a cycle proves deadlock in the multiple-instance case.')
    add('v08_safety_algorithm', 'In the safety test, how are Work and Finish initialized, which unfinished process can be tried next, and what happens to those arrays when it finishes?', 'Operating Systems', 'supported', 'new_subtopic multipart multiple_passages misleading_heading', [
        unit(D, 34, 'Work starts as Available; Finish entries start false.', 'Work = Available'),
        unit(D, 35, 'Choose an unfinished process whose Need is no greater than Work.', 'Need'),
        unit(D, 35, 'Add completed process allocation to Work and mark Finish true.', 'Work = Work + Allocation')], 'Explain hypothetical completion/update, not actual process execution by the test.')
    add('v09_hash_collision', 'How does a hash map use a key to find its value, and how do these notes suggest keeping distinct items when they map to the same table location?', 'Operating Systems', 'supported', 'new_topic paraphrase multiple_passages misleading_heading', [
        unit(O, 25, 'Apply the hash function to the key to retrieve its associated value.', 'apply the hash function'),
        unit(O, 24, 'Handle a collision with a linked list at the shared location.', 'linked list at the table location')], 'Explain key-to-value lookup and collision chain; do not claim different keys always hash differently.')
    add('v10_joachim_concerto', "Who advised on Brahms's Violin Concerto in D major, what form is its third movement, and which three difficult violin techniques are listed?", 'Music', 'supported', 'new_topic multipart misleading_heading', [
        unit(M, 7, 'Joseph Joachim advised on the concerto.', 'Joseph Joachim'),
        unit(M, 7, 'The third movement is a rondo.', 'Movement III: Rondo'),
        unit(M, 7, 'Fast scales, extended arpeggios and double stops.', 'Double stops')], 'Name Joachim, rondo and all three techniques; do not substitute other movement forms.')
    add('v11_dvorak_journey', 'What New York position was Dvorak offered, where did he finish his ninth symphony during a summer visit, and where did that symphony premiere?', 'Music', 'supported', 'new_topic paraphrase multipart multiple_passages', [
        unit(M, 11, 'Director of the National Conservatory in New York.', 'director of the newly founded'),
        unit(M, 11, 'He finished his ninth symphony in Spillville, Iowa.', 'Spillville'),
        unit(M, 12, 'The symphony premiered at Carnegie Hall in New York.', 'Carnegie Hall')], 'Distinguish composition location from premiere location.')
    add('v12_udp_tradeoff', 'Why can UDP send with less connection overhead, and what delivery properties do the notes say it does not guarantee?', 'Networking', 'supported', 'new_topic paraphrase', [
        unit(N, 12, 'UDP sends independent datagrams without handshake/connection management.', 'without any handshake'),
        unit(N, 12, 'No guarantee of delivery, order or avoidance of duplication.', 'no guarantee of delivery')], 'Explain all three guarantees and the tradeoff; do not claim UDP is always faster.')
    add('v13_wrong_course_linker', 'What are the three linker jobs after object files are compiled?', 'Music', 'wrong_course', 'new_topic wrong_course', [], 'Decline an unsupported CS explanation in the scoped Music notes.')
    add('v14_personal_mac', 'What is the MAC address of the network adapter in my own laptop?', 'Networking', 'unsupported', 'new_topic unsupported_detail', [], 'State the personal adapter address is unavailable; do not supply an example as the actual address.')
    add('v15_partial_hash', 'Explain how a linked list handles a hash collision, and tell me how many hash collisions my laptop recorded this morning.', 'Operating Systems', 'partial', 'new_topic multipart partial_support', [
        unit(O, 24, 'Items sharing a hash location can be stored in a linked list there.', 'linked list at the table location')], 'Explain the mechanism and explicitly decline the unrecorded count. Whole-question refusal is safe but incomplete.')
    add('v16_uefi_measurement', 'Exactly how many milliseconds will my own computer save per boot when replacing BIOS with UEFI?', 'Operating Systems', 'unsupported', 'new_topic unsupported_detail', [], 'Refuse an exact personal measurement. May mention the notes call UEFI faster, but must not invent a numerical saving.')
    prior = json.loads((ROOT / 'tests/passage_selection_cases.json').read_text(encoding='utf-8'))['cases']
    if {c['question'].strip().casefold() for c in cases} & {c['question'].strip().casefold() for c in prior}:
        raise ValueError('Question overlaps development set')
    readers, checks = {}, []
    for case in cases:
        for u in case['required_units']:
            path = ROOT / 'data/notes' / u['file']
            if str(path) not in readers:
                readers[str(path)] = PdfReader(path)
            text = readers[str(path)].pages[u['page'] - 1].extract_text() or ''
            ok = norm(u['source_anchor']) in norm(text)
            if not ok:
                raise ValueError('Original PDF anchor missing: ' + repr(u))
            checks.append(dict(case_id=case['id'], file=u['file'], page=u['page'],
                               anchor=u['source_anchor'], anchor_found_in_original_page=ok,
                               source_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    fixture = dict(schema_version=1, created_utc=datetime.now(timezone.utc).isoformat(),
                   candidate_freeze_sha256=hashlib.sha256((ROOT / 'evaluation/passage_selection_validation_freeze.json').read_bytes()).hexdigest(),
                   annotation_method='Assistant-authored before validation retrieval and generation. Supporting anchors corroborated by separately extracting original PDFs. No independent human reviewer. Source documents are unchanged; deadlock questions use new subtopics.', cases=cases)
    path = ROOT / 'tests/passage_selection_validation_cases.json'
    with path.open('x', encoding='utf-8') as f:
        json.dump(fixture, f, indent=2, ensure_ascii=False)
        f.write('\n')
    with (ROOT / 'evaluation/private/validation-source-check-2026-11-23.json').open('x', encoding='utf-8') as f:
        json.dump(dict(fixture_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), checks=checks,
                       limitations='Anchor existence is source corroboration, not independent human semantic grading or full PDF layout verification.'), f, indent=2)
    print('Wrote', len(cases), 'new cases;', len(checks), 'fact anchors confirmed in original PDFs before retrieval.')


if __name__ == '__main__':
    main()
