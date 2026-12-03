/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements. See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership. The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License. You may obtain a copy of the License at
 *
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied. See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
package org.apache.fineract.portfolio.loanaccount.domain;

import java.time.LocalDate;
import java.util.Collection;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface LoanRepository extends JpaRepository<Loan, Long>, JpaSpecificationExecutor<Loan> {

    String FIND_CLIENT_OR_JLG_LOANS_DISBURSED_AFTER = "select l from Loan l where (l.actualDisbursementDate IS NOT NULL and l.actualDisbursementDate > :disbursementDate) and "
            + "l.client.id = :clientId order by l.actualDisbursementDate";

    // "group" is a reserved word in Spring Data JPA's EQL parser, so queries on Loan.group are native or derived.
    String FIND_MAX_GROUP_LOAN_COUNTER_QUERY = "select max(l.loan_counter) from m_loan l where l.group_id = :groupId "
            + "and l.loan_type_enum = :loanType";

    String FIND_MAX_GROUP_LOAN_PRODUCT_COUNTER_QUERY = "select max(l.loan_product_counter) from m_loan l where "
            + "l.group_id = :groupId and l.loan_type_enum = :loanType and l.product_id = :productId";

    String FIND_MAX_CLIENT_OR_JLG_LOAN_COUNTER_QUERY = "Select MAX(l.loanCounter) from Loan l where " + "l.client.id = :clientId";

    String FIND_MAX_CLIENT_OR_JLG_LOAN_PRODUCT_COUNTER_QUERY = "Select MAX(l.loanProductCounter) from Loan l where "
            + "l.client.id = :clientId and l.loanProduct.id = :productId";

    String FIND_CLIENT_OR_JLG_LOANS_TO_UPDATE = "select l from Loan l where l.loanCounter > :loanCounter and "
            + "l.client.id = :clientId order by l.loanCounter";

    String FIND_CLIENT_LOANS_TO_UPDATE_LOANPRODUCT_COUNTER = "select l from Loan l where l.loanProductCounter > :loanProductCounter"
            + " and l.client.id = :clientId and l.loanCounter is NULL order by l.loanProductCounter";

    String FIND_ACTIVE_LOANS_PRODUCT_IDS_BY_CLIENT = "Select loan.loanProduct.id from Loan loan where "
            + "loan.client.id = :clientId and loan.loanStatus = :loanStatus group by loan.loanProduct.id";

    String FIND_ACTIVE_LOANS_PRODUCT_IDS_BY_GROUP = "select l.product_id from m_loan l where "
            + "l.group_id = :groupId and l.loan_status_id = :loanStatus and l.client_id is null group by l.product_id";

    String DOES_CLIENT_HAVE_NON_CLOSED_LOANS = "select case when (count (loan) > 0) then 'true' else 'false' end from Loan loan where loan.client.id = :clientId and loan.loanStatus in (100,200,300,303,304,700)";

    String DOES_PRODUCT_HAVE_NON_CLOSED_LOANS = "select case when (count (loan) > 0) then 'true' else 'false' end from Loan loan where loan.loanProduct.id = :productId and loan.loanStatus in (100,200,300,303,304,700)";

    String FIND_NON_CLOSED_BY_ACCOUNT_NUMBER = "select loan from Loan loan where loan.accountNumber = :accountNumber and loan.loanStatus in (100,200,300,303,304)";

    String FIND_NON_CLOSED_LOAN_THAT_BELONGS_TO_CLIENT = "select loan from Loan loan where loan.id = :loanId and loan.loanStatus = 300 and loan.client.id = :clientId";

    String FIND_BY_ACCOUNT_NUMBER = "select loan from Loan loan where loan.accountNumber = :accountNumber";

    default List<Loan> getGroupLoansDisbursedAfter(LocalDate disbursementDate, Long groupId, Integer loanType) {
        return findByActualDisbursementDateGreaterThanAndGroup_IdAndLoanTypeOrderByActualDisbursementDate(disbursementDate, groupId,
                loanType);
    }

    List<Loan> findByActualDisbursementDateGreaterThanAndGroup_IdAndLoanTypeOrderByActualDisbursementDate(LocalDate disbursementDate,
            Long groupId, Integer loanType);

    @Query(FIND_CLIENT_OR_JLG_LOANS_DISBURSED_AFTER)
    List<Loan> getClientOrJLGLoansDisbursedAfter(@Param("disbursementDate") LocalDate disbursementDate, @Param("clientId") Long clientId);

    @Query(value = FIND_MAX_GROUP_LOAN_COUNTER_QUERY, nativeQuery = true)
    Integer getMaxGroupLoanCounter(@Param("groupId") Long groupId, @Param("loanType") Integer loanType);

    @Query(value = FIND_MAX_GROUP_LOAN_PRODUCT_COUNTER_QUERY, nativeQuery = true)
    Integer getMaxGroupLoanProductCounter(@Param("productId") Long productId, @Param("groupId") Long groupId,
            @Param("loanType") Integer loanType);

    @Query(FIND_MAX_CLIENT_OR_JLG_LOAN_COUNTER_QUERY)
    Integer getMaxClientOrJLGLoanCounter(@Param("clientId") Long clientId);

    @Query(FIND_MAX_CLIENT_OR_JLG_LOAN_PRODUCT_COUNTER_QUERY)
    Integer getMaxClientOrJLGLoanProductCounter(@Param("productId") Long productId, @Param("clientId") Long clientId);

    default List<Loan> getGroupLoansToUpdateLoanCounter(Integer loanCounter, Long groupId, Integer groupLoanType) {
        return findByLoanCounterGreaterThanAndGroup_IdAndLoanTypeOrderByLoanCounter(loanCounter, groupId, groupLoanType);
    }

    List<Loan> findByLoanCounterGreaterThanAndGroup_IdAndLoanTypeOrderByLoanCounter(Integer loanCounter, Long groupId,
            Integer groupLoanType);

    @Query(FIND_CLIENT_OR_JLG_LOANS_TO_UPDATE)
    List<Loan> getClientOrJLGLoansToUpdateLoanCounter(@Param("loanCounter") Integer loanCounter, @Param("clientId") Long clientId);

    default List<Loan> getGroupLoansToUpdateLoanProductCounter(Integer loanProductCounter, Long groupId, Integer groupLoanType) {
        return findByLoanProductCounterGreaterThanAndGroup_IdAndLoanTypeAndLoanCounterIsNullOrderByLoanProductCounter(loanProductCounter,
                groupId, groupLoanType);
    }

    List<Loan> findByLoanProductCounterGreaterThanAndGroup_IdAndLoanTypeAndLoanCounterIsNullOrderByLoanProductCounter(
            Integer loanProductCounter, Long groupId, Integer groupLoanType);

    @Query(FIND_CLIENT_LOANS_TO_UPDATE_LOANPRODUCT_COUNTER)
    List<Loan> getClientLoansToUpdateLoanProductCounter(@Param("loanProductCounter") Integer loanProductCounter,
            @Param("clientId") Long clientId);

    default List<Loan> findByClientIdAndGroupId(Long clientId, Long groupId) {
        return findByClient_IdAndGroup_Id(clientId, groupId);
    }

    List<Loan> findByClient_IdAndGroup_Id(Long clientId, Long groupId);

    default List<Loan> findByClientIdAndGroupIdAndLoanStatus(Long clientId, Long groupId, Collection<Integer> loanStatuses) {
        return findByClient_IdAndGroup_IdAndLoanStatusIn(clientId, groupId, loanStatuses);
    }

    List<Loan> findByClient_IdAndGroup_IdAndLoanStatusIn(Long clientId, Long groupId, Collection<Integer> loanStatuses);

    @Query("select loan from Loan loan where loan.client.id = :clientId")
    List<Loan> findLoanByClientId(@Param("clientId") Long clientId);

    default List<Loan> findByGroupId(Long groupId) {
        return findByGroup_IdAndClient_IdIsNull(groupId);
    }

    List<Loan> findByGroup_IdAndClient_IdIsNull(Long groupId);

    @Query("select loan from Loan loan where loan.glim.id = :glimId")
    List<Loan> findByGlimId(@Param("glimId") Long glimId);

    @Query("select loan from Loan loan where loan.id IN :ids and loan.loanStatus IN :loanStatuses and loan.loanType IN :loanTypes")
    List<Loan> findByIdsAndLoanStatusAndLoanType(@Param("ids") Collection<Long> ids,
            @Param("loanStatuses") Collection<Integer> loanStatuses, @Param("loanTypes") Collection<Integer> loanTypes);

    @Query("select loan.id from Loan loan where loan.actualDisbursementDate > :disbursalDate order by loan.actualDisbursementDate")
    List<Long> getLoansDisbursedAfter(@Param("disbursalDate") LocalDate disbursalDate);

    @Query("select loan from Loan loan where loan.client.office.id IN :officeIds and loan.loanStatus IN :loanStatuses")
    List<Loan> findByClientOfficeIdsAndLoanStatus(@Param("officeIds") Collection<Long> officeIds,
            @Param("loanStatuses") Collection<Integer> loanStatuses);

    default List<Loan> findByGroupOfficeIdsAndLoanStatus(Collection<Long> officeIds, Collection<Integer> loanStatuses) {
        return findByGroup_Office_IdInAndLoanStatusIn(officeIds, loanStatuses);
    }

    List<Loan> findByGroup_Office_IdInAndLoanStatusIn(Collection<Long> officeIds, Collection<Integer> loanStatuses);

    /*** FIXME: Add more appropriate names for the query ***/
    @Query(FIND_ACTIVE_LOANS_PRODUCT_IDS_BY_CLIENT)
    List<Long> findActiveLoansLoanProductIdsByClient(@Param("clientId") Long clientId, @Param("loanStatus") Integer loanStatus);

    @Query(value = FIND_ACTIVE_LOANS_PRODUCT_IDS_BY_GROUP, nativeQuery = true)
    List<Long> findActiveLoansLoanProductIdsByGroup(@Param("groupId") Long groupId, @Param("loanStatus") Integer loanStatus);

    @Query(DOES_CLIENT_HAVE_NON_CLOSED_LOANS)
    boolean doNonClosedLoanAccountsExistForClient(@Param("clientId") Long clientId);

    @Query(DOES_PRODUCT_HAVE_NON_CLOSED_LOANS)
    boolean doNonClosedLoanAccountsExistForProduct(@Param("productId") Long productId);

    @Query(FIND_NON_CLOSED_BY_ACCOUNT_NUMBER)
    Loan findNonClosedLoanByAccountNumber(@Param("accountNumber") String accountNumber);

    @Query(FIND_NON_CLOSED_LOAN_THAT_BELONGS_TO_CLIENT)
    Loan findNonClosedLoanThatBelongsToClient(@Param("loanId") Long loanId, @Param("clientId") Long clientId);

    @Query(FIND_BY_ACCOUNT_NUMBER)
    Loan findLoanAccountByAccountNumber(@Param("accountNumber") String accountNumber);

    boolean existsByExternalId(@Param("externalId") String externalId);

}
