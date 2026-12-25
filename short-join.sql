-- Deliberately wrong for this fixture. A number can appear in both clubs.
SELECT a.appearance_no, r.club, r.registration_no, p.name, a.shirt, a.goals
FROM pg_temp.appearances AS a
JOIN pg_temp.registrations AS r
  ON a.registration_no = r.registration_no
JOIN pg_temp.players AS p ON p.id = r.player
WHERE a.game = %s
ORDER BY a.appearance_no, r.club
