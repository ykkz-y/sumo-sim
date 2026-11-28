"""画面なしで長期間シミュレーションし、整合性チェックとバランス統計を出力する。

使い方: python tools/simtest.py [年数] [シード]
"""
import collections
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding='utf-8')

from sumo import engine, heya  # noqa: E402
from sumo.model import World  # noqa: E402


def check(world):
    mk, jr = world.active('幕内'), world.active('十両')
    assert len(mk) == engine.MAKUUCHI_SIZE, len(mk)
    assert len(jr) == engine.JURYO_SIZE, len(jr)
    keys = [r.key() for r in mk + jr]
    assert len(set(keys)) == len(keys), '番付の重複'
    for r in mk + jr:
        assert len(r.stars) == world.day, (r.shikona, r.stars, world.day)
        assert r.wins + r.losses + r.absences == world.day
        assert len(set(r.opponents)) == len(r.opponents), f'再戦: {r.shikona}'
        assert not any(heya.same(r, world.rikishi[i]) for i in r.opponents), f'同部屋対戦: {r.shikona}'


def main():
    years = int(sys.argv[1]) if len(sys.argv) > 1 else 50
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    w = engine.new_world(seed)
    champ_wins, champ_rank = collections.Counter(), collections.Counter()
    n_y, n_o, playoffs, entrants, retire_age, moves_bad = [], [], 0, 0, [], 0
    top_wins = collections.defaultdict(list)
    wari, wari_basho, wari_yusho = 0, 0, 0
    n_broken = 0  # 割崩しで崩した上位の取組
    met = collections.defaultdict(lambda: [0, 0])  # 上位同士の対戦: [組まれた, 組まれるべき]
    jun_met = collections.defaultdict(lambda: [0, 0])  # 優勝者と同点・次点の対戦: [対戦あり, 全体]
    musubi_ok = [0, 0]  # 千秋楽の結びが横綱同士: [そうなった, 横綱が2人以上取った場所]
    n_heya, max_seki, same_playoff = [], [], 0
    t0 = time.time()
    for b in range(years * 6):
        check(w)
        while not w.finished:
            engine.advance_day(w)
            check(w)
        h = w.history[-1]
        n_wari = sum(1 for s in w.news if '割崩し 優勝争い' in s)
        n_broken += sum(1 for s in w.news if '割崩しのため' in s)
        wari += n_wari
        wari_basho += n_wari > 0
        champ = w.rikishi[h['yusho']]
        wari_yusho += champ.rank == '前頭' and champ.num >= engine.WARI_MIN_NUM
        ups = [r for r in w.active('幕内') if r.rank in ('横綱', '大関') and not r.absences]
        for i, a in enumerate(ups):
            for b in ups[i + 1:]:
                if heya.same(a, b):
                    continue
                kind = '横綱同士' if a.rank == b.rank == '横綱' else '大関同士' if a.rank == b.rank else '横綱大関'
                met[kind][0] += b.id in a.opponents
                met[kind][1] += 1
        for a in ups:
            for b in w.active('幕内'):
                if b.rank in ('関脇', '小結') and not b.absences and not heya.same(a, b):
                    met['横綱大関と三役'][0] += b.id in a.opponents
                    met['横綱大関と三役'][1] += 1
        # 千秋楽に2人以上の横綱が取ったなら、結び(幕内の最初の取組)は横綱同士のはず
        yr = [r for r in w.active('幕内') if r.rank == '横綱' and r.stars[14] in '○●']
        ys = {r.id for r in yr}
        if len(ys) >= 2 and not any(heya.same(a, b) for a in yr for b in yr if a is not b):
            musubi = next(x for x in w.days[14] if x['div'] == '幕内')
            musubi_ok[0] += {musubi['a'], musubi['b']} <= ys
            musubi_ok[1] += 1
        for jid in h['jun']:
            j = w.rikishi[jid]
            kind = '同点' if h['playoff'] else f'次点{min(h["w"] - j.wins, 3)}差' + ('以上' if h['w'] - j.wins >= 3 else '')
            jun_met[kind][0] += jid in champ.opponents
            jun_met[kind][1] += 1
        champ_wins[h['w']] += 1
        same_playoff += any(s.startswith('同部屋決定戦') for s in w.news)
        n_heya.append(len(heya.open_heya(w)))
        max_seki.append(max(heya.sekitori_count(w).values()))
        champ_rank[h['label'][1:3]] += 1
        playoffs += bool(h['playoff'])
        for r in w.active('幕内'):
            if r.rank in ('横綱', '大関', '関脇', '小結') and not r.absences:
                top_wins[r.rank].append(r.wins)
        n_y.append(sum(r.rank == '横綱' for r in w.active()))
        n_o.append(sum(r.rank == '大関' for r in w.active()))
        before = {r.id: (r.key(), r.wins) for r in w.active() if r.rank in ('前頭', '十両')}
        engine.advance_day(w)  # 番付発表
        entrants += sum(1 for s in w.news if s.startswith('新十両'))
        for r in w.rikishi.values():
            if r.retired_at == w.basho_index - 1 and r.retire_reason == '引退':
                retire_age.append(r.age)
            if r.active and r.id in before and r.rank in ('前頭', '十両'):
                k, wins = before[r.id]
                moves_bad += (wins >= 8 and r.key() > k) or (wins < 8 and r.key() < k)
    dt = time.time() - t0
    n = years * 6
    print(f'{years}年 ({n}場所) {dt:.1f}秒  1場所あたり {dt / n * 1000:.0f}ms')
    print('優勝成績:', dict(sorted(champ_wins.items())))
    print('優勝者の地位:', dict(champ_rank), ' 決定戦:', playoffs)
    print(f'横綱 平均{sum(n_y) / n:.2f}人 (0人の場所 {n_y.count(0)}, 最大 {max(n_y)})'
          f' / 大関 平均{sum(n_o) / n:.2f}人 (0人 {n_o.count(0)}, 最大 {max(n_o)})')
    for k, v in top_wins.items():
        print(f'  {k} 皆勤時の平均 {sum(v) / len(v):.2f}勝')
    print(f'新十両 {entrants / n:.2f}人/場所  引退年齢 平均{sum(retire_age) / len(retire_age):.1f}歳'
          f'  不自然な番付移動 {moves_bad}件')
    print(f'割崩し {wari}番 (発生した場所 {wari_basho}/{n}、崩した上位の取組 {n_broken}番)  前頭{engine.WARI_MIN_NUM}枚目以下の優勝 {wari_yusho}回')
    print('上位同士の対戦実施率(両者皆勤):', {k: f'{m}/{t}' for k, (m, t) in met.items()})
    print(f'千秋楽の結びが横綱同士: {musubi_ok[0]}/{musubi_ok[1]}')
    print('優勝者と同点・次点の対戦率:', {k: f'{m}/{t} ({m / t:.0%})' for k, (m, t) in sorted(jun_met.items())})
    founded = sum(1 for h in w.heya if h['founded'] >= 0)
    closed = sum(1 for h in w.heya if h['closed'] >= 0)
    print(f'部屋 平均{sum(n_heya) / n:.1f} (最少{min(n_heya)} 最多{max(n_heya)}) 創設{founded} 閉鎖{closed}'
          f'  1部屋の関取 最多の平均{sum(max_seki) / n:.1f}人 (最大{max(max_seki)})  同部屋決定戦 {same_playoff}場所')
    yusho = collections.Counter()
    for r in w.rikishi.values():
        yusho[r.heya] += r.yusho
    print('部屋別優勝:', [(w.heya[i]['name'], c) for i, c in yusho.most_common(6)])
    print('師匠交代:', sum(len(h['masters']) - 1 for h in w.heya), '回  元力士の師匠:',
          sum(1 for h in w.heya for m in h['masters'] if m['id'] >= 0), '人')
    print('優勝回数上位:', [(r.shikona, r.yusho, r.best_label) for r in
                      sorted(w.rikishi.values(), key=lambda r: -r.yusho)[:8]])
    print('横綱経験者:', sum(1 for r in w.rikishi.values() if r.best_key[0] == 0),
          ' 大関止まり:', sum(1 for r in w.rikishi.values() if r.best_key[0] == 1),
          ' 力士総数:', len(w.rikishi))
    print('現在の幕内上位:')
    for r in w.active('幕内')[:12]:
        print(f'  {r.label():6} {r.shikona:6} {int(r.age)}歳 総合{engine.overall(r):.0f} {r.record()} {r.stars}')

    path = os.path.join(tempfile.gettempdir(), 'sumo_simtest.json')
    w.save(path)
    w2 = World.load(path)
    assert w2.to_dict() == w.to_dict(), 'セーブ/ロードで内容が変化'
    print(f'セーブ/ロード OK ({os.path.getsize(path) / 1e6:.1f}MB)')
    os.remove(path)


if __name__ == '__main__':
    main()
