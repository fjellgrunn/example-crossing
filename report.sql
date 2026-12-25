-- A worn shirt is a property of an appearance. The registration locates the player.
SELECT a.appearance_no, r.club, r.registration_no, p.name, a.shirt, a.goals
FROM pg_temp.appearances AS a
JOIN pg_temp.registrations AS r
  ON (a.club, a.season, a.registration_no) = (r.club, r.season, r.registration_no)
JOIN pg_temp.players AS p ON p.id = r.player
WHERE a.game = %s
ORDER BY a.appearance_no, r.club
