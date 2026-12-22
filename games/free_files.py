"""Written by tools/make_free.py: address -> (size, SHA-256, size when unpacked)."""
FILES = {
    "https://cdn.openttd.org/opengfx-releases/8.0/opengfx-8.0-all.zip":
        (3583152, "43a0c1dabf39cb865394f3a6cc36d4da5c10ecfaaf55652043104806810903be", 5396480),
    "https://cdn.openttd.org/openmsx-releases/0.4.2/openmsx-0.4.2-all.zip":
        (140204, "5a4277a2e62d87f2952ea5020dc20fb2f6ffafdccf9913fbf35ad45ee30ec762", 798720),
    "https://cdn.openttd.org/opensfx-releases/1.0.3/opensfx-1.0.3-all.zip":
        (11566000, "e0a218b7dd9438e701503b0f84c25a97c1c11b7c2f025323fb19d6db16ef3759", 13291520),
    "https://cdn.openttd.org/openttd-releases/16.0/openttd-16.0-windows-win64.zip":
        (11807788, "db4a41bb5f5c4fa331a4fa0fd3a35222d3c61465351955c67001d701b435038a", 34692031),
    "https://ddnet.org/downloads/DDNet-20.2.1-win64.zip":
        (63834411, "92cebdd9ef12d6c72b06771d99aeb39bbd0f8b1d07092df7c28f0477b172a8f9", 98446695),
    "https://dl.xonotic.org/xonotic-0.8.6.zip":
        (1238439495, "50850f8d800e7499722f6ea61e478e96464a375494b5a24da93aa0598cbe964d", 1353022920),
    "https://downloads.scummvm.org/frs/extras/Beneath%20a%20Steel%20Sky/bass-cd-1.2.zip":
        (69377781, "53209b9400eab6fd7fa71518b2f357c8de75cfeaa5ba57024575ab79cc974593", 72861811),
    "https://downloads.scummvm.org/frs/extras/Drascula_%20The%20Vampire%20Strikes%20Back/drascula-1.0.zip":
        (32842993, "b731f6cb5a22ba8b4c3b3362f570b9a10a67b6cb0b395394b19a94b36e4e42de", 32896514),
    "https://downloads.scummvm.org/frs/extras/Drascula_%20The%20Vampire%20Strikes%20Back/drascula-audio-mp3-2.0.zip":
        (29426782, "32bdb6d5163e538ffe20f6320e20e0b24050823be516775364be629ab1b52eee", 33901700),
    "https://downloads.scummvm.org/frs/extras/Dreamweb/dreamweb-cd-uk-1.1.zip":
        (226067188, "4a6f13911ce67d62c526e41048ec067b279f1b378c9210f39e0ce8d3f2b80142", 271152260),
    "https://downloads.scummvm.org/frs/extras/Flight%20of%20the%20Amazon%20Queen/FOTAQ_Talkie-1.1.zip":
        (33744817, "a25cdd5e003a0a5e402af99b218cc7ea81ad032cb36b8c05df3bd1167038d8a8", 51227754),
    "https://downloads.scummvm.org/frs/extras/God%20of%20Thunder/gotfree.zip":
        (1059686, "94962e6fcbc6d547debda11224d00fdec7a0d03bacdf7d82d08ed8ea289c0c5e", 1408162),
    "https://downloads.scummvm.org/frs/extras/Griffon%20Legend/griffon-1.0.zip":
        (9552316, "0aad5fb10f51afb5c121cf04cc86539a6f0d89db85809f9e1767dfdc8d3191a4", 44243345),
    "https://downloads.scummvm.org/frs/extras/Lure%20of%20the%20Temptress/lure-1.1.zip":
        (5678861, "f3178245a1483da1168c3a11e70b65d33c389f1f5df63d4f3a356886c1890108", 7215043),
    "https://downloads.scummvm.org/frs/extras/Mystery%20House/MYSTHOUS.zip":
        (59353, "ada412228a149394489b28c6c7f9ebab0722b52e04732fd0aa22949673cfa3a0", 143360),
    "https://downloads.scummvm.org/frs/extras/Nippon%20Safes/nippon-1.0.zip":
        (1977894, "53e7e2c60065e4aed193169bbcdcfd1113fa68d3efe1c8240ba073c0e20d613f", 6495847),
    "https://downloads.scummvm.org/frs/extras/SLUDGE/cubert.zip":
        (11089204, "594c2c88405d239be689526e3af94bf164c60a9d40e01bee53fdc64c2ba8051c", 19908895),
    "https://downloads.scummvm.org/frs/extras/SLUDGE/frasse-2.03.zip":
        (84623698, "b36bac0f36231ba7077584ea5f968e7ce25a81d0d901806af502e53aa6654641", 95010874),
    "https://downloads.scummvm.org/frs/extras/SLUDGE/lifeflashesby.zip":
        (156473936, "04d5058429f7354fe7b9305a5bc35ad6ebc2a0bac461140ed1a7309604c5dc7b", 163794266),
    "https://downloads.scummvm.org/frs/extras/SLUDGE/nsc.zip":
        (7883785, "b269b11fc74ceeeeaa8692d2f695786ce6bd9b104a7bbf7fdf913ab62d45b4de", 12953969),
    "https://downloads.scummvm.org/frs/extras/SLUDGE/outoforder.zip":
        (10606154, "e57a2fda60ff41e3d22ee6ac763de89762eaeb719104d8851662f1d6146f38ec", 21136172),
    "https://downloads.scummvm.org/frs/extras/SLUDGE/robinsrescue.zip":
        (14149282, "5727726234a85633f4bc5327f238de82cf6844cbc68d097c9ba3c9e798314859", 14413769),
    "https://downloads.scummvm.org/frs/extras/Sfinx/sfinx-en-v1.1.zip":
        (16549117, "f516b30a046526f78cbc923d8f907d267ab964ccd9b770afc72350e8d467ec4d", 34313119),
    "https://downloads.scummvm.org/frs/extras/Soltys/soltys-en-v1.0.zip":
        (3484518, "87b89e654b8a5b8ebe342cb4c5c6049ab9a43a5efb474d9c49bafb77dcce48f6", 8482368),
    "https://downloads.scummvm.org/frs/extras/Wintermute/helga_deep_in_trouble.zip":
        (177322133, "337b32ef061cd7466396c7cfc84313967128732b5ff34c8bd04bcd4f323b3945", 189578622),
    "https://downloads.scummvm.org/frs/scummvm/2026.4.0/scummvm-2026.4.0-win32-x86_64.zip":
        (123325985, "fb60cfc0828ed86ef24a60c04b9390676493ab85892d81c56d1de90367d56736", 209928288),
    "https://github.com/00-Evan/shattered-pixel-dungeon/releases/download/v4.0.4/ShatteredPD-v4.0.4-Windows.zip":
        (108805052, "54758084b696d9e0c4f2d34c3561566edf6a79aa7c4746bab59a31214aaebd54", 126287930),
    "https://github.com/AntonioND/ucity/releases/download/v1.3/ucity.gbc":
        (131072, "9422ee2ca7b7ea1d46b58b2a429fff3f354dfd3e732dee1e7ae6220f148ce6e0", 131072),
    "https://github.com/CleverRaven/Cataclysm-DDA/releases/download/0.I-1/cdda-windows-with-graphics-x64-2026-09-19-2324.zip":
        (197868233, "c0a90bfc78e5319733abea1c10ea0c0bd7e7e05a842566e9d6da90c5486e01da", 516410842),
    "https://github.com/NovaSquirrel/NovaTheSquirrel/releases/download/v1.0.6a/nova.nes":
        (262160, "e4780e90b9d1587489bfb797d2ca395be21371ea9262fa9f87f99324ec6960ab", 262160),
    "https://github.com/SuperTux/supertux/releases/download/v0.7.0.1/SuperTux-v0.7.0.1-win64-portable.zip":
        (317316958, "0c13027f052d8978715c81bb131c33364309eec94179a408388c5bf4ed995fc9", 435097828),
    "https://github.com/Warzone2100/warzone2100/releases/download/4.7.0/warzone2100_win_x64_archive.zip":
        (392936210, "2deed0a8cfe30a188681f1fea11d75fdcdef30075254b1cd90799868ce1c6104", 460603519),
    "https://github.com/andrei-drexler/ironwail/releases/download/v0.8.2/ironwail-0.8.2-win64.zip":
        (2538274, "0e54e9089ce72bad73c288148cfb5474a00b05d9e1da1c8feb0b76665faf7d01", 5594002),
    "https://github.com/angband/angband/releases/download/4.2.6/Angband-4.2.6-win.zip":
        (24575817, "83f9f92354c02093ec660dda67fedee281e2cb1455207ed1170e32ce8e1c9d60", 29102890),
    "https://github.com/crawl/crawl/releases/download/0.35.0/dcss-0.35.0-win32-tiles.zip":
        (27388378, "48972645ffefe69b3f891177c78d233eafb2b21ab66f24b96b80492d9f85fd96", 48243657),
    "https://github.com/endless-sky/endless-sky/releases/download/v0.11.4/EndlessSky-win64-v0.11.4.zip":
        (370965835, "d795bf08472089ade412fa3d1167bb6f0ee0cb553025a930328d635de6364ccc", 422084282),
    "https://github.com/fabiangreffrath/crispy-doom/releases/download/crispy-doom-7.2/crispy-doom-7.2.0-win64.zip":
        (9924686, "c04feca63c00fd4c381c53cce8444a2bb520020be38368ce80da60484c94f2ab", 21626270),
    "https://github.com/freedoom/freedoom/releases/download/v0.13.0/freedoom-0.13.0.zip":
        (24143781, "3f9b264f3e3ce503b4fb7f6bdcb1f419d93c7b546f4df3e874dd878db9688f59", 61716528),
    "https://github.com/lavenderdotpet/LibreQuake/releases/download/v0.09-beta/full.zip":
        (115678161, "623e463b35811216244f9ba15e0c45abc1765288650b5e3d36a899b35e4bcf3d", 252557855),
    "https://github.com/mamedev/mame/releases/download/mame0289/mame0289b_x64.exe":
        (87626249, "a1aa7912168c9d1b05e611906bc21b8b9be3935822aead36d12a1da363150b7d", 602753141),
    "https://github.com/mgba-emu/mgba/releases/download/0.10.5/mGBA-0.10.5-win64.7z":
        (14156919, "b497a57c7d9093834dadc64f33a90f7c411439c21fdb8a0143255a45ea37563a", 50791622),
    "https://github.com/opentyrian/opentyrian/releases/download/v2.1.20260913/opentyrian-v2.1.20260913-windows-x86_64.zip":
        (6092537, "7eddbe42439392ee8b2ffbe38c1c20a768da0c4afcc795ca31928c9dd6068f60", 14865033),
    "https://github.com/pinobatch/croom-nes/releases/download/v0.02a/croom.nes":
        (24592, "2ce17df1ad66a8a0533c0a8739f5b5ebe275c264924bbe350c42c5ac0394f20e", 24592),
    "https://github.com/pinobatch/libbet/releases/download/v0.08/libbet.gb":
        (32768, "3607412031c8287cf878299ce96e581e85b852dde703806343b95576fa3ff1a9", 32768),
    "https://github.com/pinobatch/thwaite-nes/releases/download/v0.04/thwaite.nes":
        (24592, "a2df24d9c9f72e56c2fdc4c703becc47a5700ad0158da8208247635ebeb3779c", 24592),
    "https://github.com/supertuxkart/stk-code/releases/download/1.5/SuperTuxKart-1.5-win.zip":
        (922430727, "9df7e2d67e8562127a3bb633030f1bd4ee77fa9e7f0ae110897473025af8acdc", 1586076164),
    "https://github.com/teeworlds/teeworlds/releases/download/0.7.5/teeworlds-0.7.5-win64.zip":
        (10255484, "83cd75884a0e8339b4910da1bfe4d737af794d35600cd065e7c2222750b37585", 14326377),
    "https://github.com/tmewett/BrogueCE/releases/download/v1.16/BrogueCE-v1.16-windows-x86_64.zip":
        (1833189, "035bcc5f0ec591a6c1c187c404829e8dc52babc35502606a974009d81a80538b", 4297601),
    "https://github.com/yairm210/Unciv/releases/download/5.0.8/Unciv-Windows64.zip":
        (105202601, "ef0a06bf86f786e8f54666b4c776c9488a546df013bb94572cd3b4688245be18", 211034001),
    "https://retro.dieergames.hu/files/adventure.zip":
        (162285, "7ce46c8ac7916910fb8e673e0bd6fb8549e5840454147a2e17fa474d8a35d1a6", 307944),
    "https://retro.dieergames.hu/files/spacewar.zip":
        (74457, "363070bf289572fe5e5b7bf4d76a7637060a91d384356beb0f8380013a4ccc8f", 112962),
    "https://retro.dieergames.hu/files/zork1.zip":
        (159440, "44012e9f7fb09d79528810ba16883cace50f27e6997321f99948d5f3f4e3b99b", 211941),
    "https://retro.dieergames.hu/files/zork2.zip":
        (164235, "04094793ccf5632d28a9e39b7eba3da0d5f672f25b6732818a3f3135f7a8ad5d", 217596),
    "https://retro.dieergames.hu/files/zork3.zip":
        (158015, "7de894d6e720dff29ccf962214d5942eaf2b2479db752eaabf6d085ea874a05d", 213126),
    "https://www.mamedev.org/roms/alienar/alienar.zip":
        (17005, "cc0e0f7e284d6ec8d3c5e3c161e8ff330bf345bfa7ddf45df917ec9fbd772152", 49152),
    "https://www.mamedev.org/roms/carpolo/carpolo.zip":
        (5562, "cde6077be7cf552f2147181a3ef858ee261b0adce47198cadd16d33dedaa928f", 6016),
    "https://www.mamedev.org/roms/circus/circus.zip":
        (6152, "27d3952dba171d50ef63a7a651e063f83830d2e07e4799dadcc5c42e0371d424", 7680),
    "https://www.mamedev.org/roms/crash/crash.zip":
        (5776, "6267cd9e38b065137f4b1eaa99a24110488629c4bf31dd490d42215430f21d0e", 6656),
    "https://www.mamedev.org/roms/fax/fax.zip":
        (198449, "52ff9720e9a85acafa07c1d6dc1cd167b6596fd20133b86e5489f4ed3e7380f1", 221760),
    "https://www.mamedev.org/roms/fireone/fireone.zip":
        (23227, "2fd017b91d75d3c364510b639dc3d660b5697b4ab50de5fa19ba2bbf481736ff", 28736),
    "https://www.mamedev.org/roms/gridlee/gridlee.zip":
        (25516, "df977ceba0ae1c8d0ecf489ae8423390ff5c7c76ce95f5ee6ba9bc892b18056e", 47104),
    "https://www.mamedev.org/roms/hardhat/hardhat.zip":
        (19938, "6bb042c5a45ff1d60b4115d0ecfd58eef3e060b3c7a83670c3b197d9312fc9a4", 32768),
    "https://www.mamedev.org/roms/looping/looping.zip":
        (22684, "04cfed16f2223ad0963511118b2b8301f97f88bf36598c12586a5e2fa53ce934", 46112),
    "https://www.mamedev.org/roms/ripcord/ripcord.zip":
        (5906, "bc89a9c731745b1a04c21541c28d383be96332498a6dfdd29a44f4225e04d006", 6656),
    "https://www.mamedev.org/roms/robby/robby.zip":
        (27915, "d3f7ae3afeeedb7d2476ea05e326a6a6f6e851c969f07a1de36133fcb4d0a8d8", 40960),
    "https://www.mamedev.org/roms/robotbwl/robotbwl.zip":
        (5608, "4d8c93fc2837a7b3335082c4c15e55f62b19965669031309459738f25bf92ea6", 6176),
    "https://www.mamedev.org/roms/sidetrac/sidetrac.zip":
        (5491, "2ac03e47d67db378166b18ec3a7eaf40c3791a780a44042f80d24e9141a3f228", 7680),
    "https://www.mamedev.org/roms/spectar/spectar.zip":
        (10105, "222e4fb639571ffb0d73f4ad19376211ecfe9798067826b20e4b1790886705ba", 14656),
    "https://www.mamedev.org/roms/starfire/starfire.zip":
        (16748, "5ede6d40e3b577a810f5c02a98de2683b3c3e8d12c7fa46e12014d6e5197a408", 22592),
    "https://www.mamedev.org/roms/supertnk/supertnk.zip":
        (13383, "c24002ca4e4a63ffe11f45cc96bed4441c2a95930bff79da413fd6197eca31c0", 18528),
    "https://www.mamedev.org/roms/targ/targ.zip":
        (8157, "a24eb4fec6487c8d09ac44d87a4fefb1b453b8eb1ca5fdeb1dd73b98eaf272e3", 11616),
    "https://www.mamedev.org/roms/teetert/teetert.zip":
        (24417, "6bc87b12deaec9b528513ccba37bca1fc04236b97725190b5463942d5046b2b6", 45376),
    "https://www.mamedev.org/roms/topgunnr/topgunnr.zip":
        (135821, "faa9ae89c8f6398a938c694b93c0cc3eafa19ee2d1e7539b286cbf4262d7fc5a", 246259),
    "https://www.mamedev.org/roms/victory/victory.zip":
        (45063, "2d67a07e65b0052921858f78f7086ea95fc0928b62cb418f9ec67177fd2c2db3", 66016),
    "https://www.nethack.org/download/5.0.0/nethack-500-win-x64-4.zip":
        (13413515, "0c45a45051dddfdbc30ca2f8da7b3e7b4f260f2dea70917eb812aa63912ee058", 28023482),
}
