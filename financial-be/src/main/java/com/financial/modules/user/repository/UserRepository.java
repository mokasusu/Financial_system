package com.financial.modules.user.repository;

import com.financial.modules.user.entity.User;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.Optional;

@Repository
public interface UserRepository extends JpaRepository<User, Long> {

    Optional<User> findByEmail(String email);

    boolean existsByEmail(String email);

    @org.springframework.data.jpa.repository.Query("select u from User u where :q = '' "
            + "or lower(u.email) like lower(concat('%', :q, '%')) "
            + "or lower(u.fullName) like lower(concat('%', :q, '%'))")
    org.springframework.data.domain.Page<User> search(
            @org.springframework.data.repository.query.Param("q") String q,
            org.springframework.data.domain.Pageable pageable);
}

